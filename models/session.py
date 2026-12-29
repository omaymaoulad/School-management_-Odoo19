from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class SchoolSession(models.Model):
    _name = 'school.session'
    _description = 'Séance'
    _order = 'date, start_hour'

    assignment_id = fields.Many2one('school.teaching.assignment', 'Affectation', required=True,
                                    ondelete='restrict')
    teacher_id = fields.Many2one(related='assignment_id.teacher_id', store=True)
    module_id = fields.Many2one(related='assignment_id.module_id', store=True)
    class_id = fields.Many2one(related='assignment_id.class_id', store=True)
    year_id = fields.Many2one(related='assignment_id.year_id', store=True)
    date = fields.Date('Date', required=True, default=fields.Date.context_today)
    start_hour = fields.Float('Début', required=True, default=8.5)
    end_hour = fields.Float('Fin', required=True, default=10.5)
    room = fields.Char('Salle', required=True)
    state = fields.Selection([('planned', 'Planifiée'), ('done', 'Appel clôturé')],
                             'Statut', default='planned', required=True, copy=False)
    attendance_ids = fields.One2many('school.attendance', 'session_id', 'Présences')

    @api.depends('module_id.name', 'date')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s - %s' % (rec.module_id.name, rec.date)

    @api.constrains('date')
    def _check_session_date(self):
        today = fields.Date.context_today(self)
        for session in self:
            if session.date <= today:
                raise ValidationError(
                    "La date de la séance doit être postérieure à aujourd'hui."
                )
    @api.constrains('date', 'start_hour', 'end_hour', 'room', 'assignment_id')
    def _check_conflicts(self):
        for rec in self:
            if not 0 <= rec.start_hour < rec.end_hour <= 24:
                raise ValidationError("Horaires invalides.")
            others = self.sudo().search([
                ('id', '!=', rec.id),
                ('date', '=', rec.date),
                ('start_hour', '<', rec.end_hour),
                ('end_hour', '>', rec.start_hour),
                '|', '|',
                ('teacher_id', '=', rec.teacher_id.id),
                ('class_id', '=', rec.class_id.id),
                ('room', '=ilike', rec.room),
            ], limit=1)
            if others:
                raise ValidationError(
                    "Conflit d'horaire (enseignant, classe ou salle) avec : %s" % others.display_name)

    def write(self, vals):
        if not self.env.su:
            if 'state' in vals:
                raise AccessError(
                    "Utilisez les boutons du workflow pour modifier le statut."
                )

            if not self.env.user.has_group(
                'school_management.group_school_admin'
            ):
                if 'assignment_id' in vals:
                    raise AccessError(
                        "Seule l'administration peut modifier l'affectation."
                    )

        changed = {'date', 'start_hour', 'end_hour', 'room'} & set(vals)

        result = super().write(vals)

        if changed:
            for rec in self:
                users = (
                    rec.class_id.sudo().student_ids.user_id
                    | rec.teacher_id.sudo().user_id
                )
                self.env['school.notification']._notify(
                    users,
                    'Emploi du temps modifié',
                    '%s : salle %s' % (rec.display_name, rec.room),
                    'timetable'
                )

        return result
    def _check_owner(self):
        self.check_access('read')
        if self.env.su or self.env.user.has_group('school_management.group_school_admin'):
            return
        if any(s.teacher_id.sudo().user_id != self.env.user for s in self):
            raise AccessError("Vous ne pouvez agir que sur vos séances.")

    def action_load_students(self):
        self._check_owner()
        for session in self:
            if session.state == 'done':
                raise UserError("L'appel est déjà clôturé.")
            missing = session.assignment_id._get_students() - session.attendance_ids.student_id
            self.env['school.attendance'].create([
                {'session_id': session.id, 'student_id': student.id} for student in missing])

    def action_close(self):
        self._check_owner()
        for session in self:
            if not session.attendance_ids:
                raise UserError("Chargez d'abord la liste des étudiants.")
        self.sudo().write({'state': 'done'})