from odoo import api, fields, models


class SchoolAbsenceAlert(models.Model):
    _name = 'school.absence.alert'
    _description = "Alerte d'absence"
    _order = 'create_date desc'

    student_id = fields.Many2one('school.student', 'Étudiant', required=True, ondelete='cascade')
    module_id = fields.Many2one('school.module', 'Module', required=True, ondelete='cascade')
    year_id = fields.Many2one('school.academic.year', 'Année', required=True)
    absence_count = fields.Integer("Nombre d'absences")
    active = fields.Boolean(default=True)

    _uniq = models.Constraint('UNIQUE(student_id, module_id, year_id)', 'Alerte déjà existante.')

    @api.depends('student_id.name', 'module_id.name')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s - %s' % (rec.student_id.name, rec.module_id.name)

    @api.model
    def _get_threshold(self): 
        return int(self.env['ir.config_parameter'].sudo().get_param(
            'school_management.absence_threshold', 3))

    @api.model
    def _refresh(self, attendances):
        """Crée, met à jour ou archive les alertes des présences modifiées."""
        threshold = self._get_threshold()
        Alert = self.sudo().with_context(active_test=False)
        keys = {(a.student_id.id, a.module_id.id, a.year_id.id) for a in attendances.sudo()}
        for student_id, module_id, year_id in keys:
            domain = [('student_id', '=', student_id), ('module_id', '=', module_id),
                      ('year_id', '=', year_id)]
            count = self.env['school.attendance'].sudo().search_count(domain + [('status', '=', 'absent')])
            alert = Alert.search(domain)
            exceeded = count > threshold          # « dépasse 3 » : alerte à la 4e
            is_new = exceeded and (not alert or not alert.active)
            if alert:
                alert.write({'absence_count': count, 'active': exceeded})
            elif exceeded:
                alert = Alert.create({'student_id': student_id, 'module_id': module_id,
                                      'year_id': year_id, 'absence_count': count})
            if is_new:
                self.env['school.notification']._notify(
                    alert.student_id.user_id, 'Alerte : absence excessive',
                    '%s : %s absences. Justification requise.' % (alert.module_id.name, count), 'absence')

    @api.model
    def _cron_check_absences(self):
        self._refresh(self.env['school.attendance'].sudo().search([('status', '=', 'absent')]))
