from odoo import _, api, models
from odoo.addons.l10n_ar_afipws_wsct.afip_utils import get_invoice_number_from_response

class AccountMove(models.Model):
    _inherit = "account.move"

    @api.onchange('partner_id')
    def _onchange_partner_journal(self):
        """l10n_ar asume que un cliente del exterior sólo se factura por un diario de
        exportación (factura E): si no hay uno, en 17.0 bloquea la elección del cliente,
        y si lo hay, cambia el diario. Para turismo, el cliente del exterior se factura
        con Factura T, así que:
        - si el diario actual es de turismo, se deja como está;
        - si la empresa no tiene diario de exportación, no se bloquea (igual que en
          18.0/19.0) y, si tiene un diario de turismo, se selecciona ese.
        El resto de los casos sigue con el comportamiento estándar."""
        expo_journals = ['FEERCEL', 'FEEWS', 'FEERCELP']
        Journal = self.env['account.journal']
        handled = self.browse()
        for rec in self:
            partner_code = rec.partner_id.l10n_ar_afip_responsibility_type_id.code
            if rec.journal_id.type != 'sale' or partner_code not in ('8', '9', '10'):
                continue
            if rec.journal_id.l10n_ar_afip_pos_system == 'WSCT':
                handled |= rec
                continue
            domain = [
                *Journal._check_company_domain(rec.company_id),
                ('l10n_latam_use_documents', '=', True),
                ('type', '=', 'sale'),
            ]
            if Journal.search_count(domain + [('l10n_ar_afip_pos_system', 'in', expo_journals)], limit=1):
                continue
            handled |= rec
            tourism_journal = Journal.search(domain + [('l10n_ar_afip_pos_system', '=', 'WSCT')], limit=1)
            if tourism_journal:
                rec.journal_id = tourism_journal
        return super(AccountMove, self - handled)._onchange_partner_journal()

    def _set_next_sequence(self):
        if self.journal_id.afip_ws != 'wsct':
            return super()._set_next_sequence()
        
        if self.afip_auth_code and self.journal_id.afip_ws and self.afip_xml_response:
            invoice_number = get_invoice_number_from_response(self.afip_xml_response)
            if invoice_number:
                last_sequence = self._get_formatted_sequence(invoice_number)
                format, format_values = self._get_sequence_format_param(last_sequence)
                format_values['year'] = self[self._sequence_date_field].year % (10 ** format_values['year_length'])
                format_values['month'] = self[self._sequence_date_field].month
                format_values['seq'] = invoice_number

                self[self._sequence_field] = format.format(**format_values)
                return
        super()._set_next_sequence()
