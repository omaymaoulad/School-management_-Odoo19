from odoo import api, fields, models


class SchoolDashboard(models.TransientModel):
    """Tableau de bord. Les compteurs respectent les Record Rules de
    l'utilisateur : un même calcul donne un résultat différent selon le rôle."""
    _name = 'school.dashboard'
    _description = 'Tableau de bord'

    name = fields.Char(default='Tableau de bord')
    students = fields.Integer(compute='_compute_counts')
    teachers = fields.Integer(compute='_compute_counts')
    exams = fields.Integer(compute='_compute_counts')
    alerts = fields.Integer(compute='_compute_counts')
    enrollments = fields.Integer(compute='_compute_counts')
    incomplete = fields.Integer(compute='_compute_counts')
    justifications = fields.Integer(compute='_compute_counts')
    results_pending = fields.Integer(compute='_compute_counts')
    assignments = fields.Integer(compute='_compute_counts')
    sessions = fields.Integer(compute='_compute_counts')
    absences = fields.Integer(compute='_compute_counts')
    results = fields.Integer(compute='_compute_counts')
    notifications = fields.Integer(compute='_compute_counts')
    absence_rate = fields.Float("Mon taux d'absence (%)", compute='_compute_absence_rate', digits=(5, 1))

    @api.depends_context('uid')
    def _compute_absence_rate(self):
        student = self.env['school.student'].search([('user_id', '=', self.env.uid)], limit=1) \
            if self.env.user.has_group('school_management.group_school_student') else None
        for dashboard in self:
            dashboard.absence_rate = student.absence_rate if student else 0

    @api.model
    def _cards(self):
        today = fields.Date.context_today(self)
        return {
            'students': ('school.student', []),
            'teachers': ('school.teacher', []),
            'exams': ('school.exam', [('date', '>=', today)]),
            'alerts': ('school.absence.alert', []),
            'enrollments': ('school.enrollment', [('state', '=', 'pending')]),
            'incomplete': ('school.student', [('file_complete', '=', False)]),
            'justifications': ('school.justification', [('state', '=', 'submitted')]),
            'results_pending': ('school.exam', [('state', '=', 'draft'),('schedule_state', '=', 'approved')]),
            'assignments': ('school.teaching.assignment', [('year_id.is_current', '=', True)]),
            'sessions': ('school.session', [('date', '>=', today)]),
            'absences': ('school.attendance', [('status', '=', 'absent')]),
            'results': ('school.result', []),
            'notifications': ('school.notification', [('is_read', '=', False),
                                                      ('user_id', '=', self.env.uid)]),
        }

    @api.depends_context('uid')
    def _compute_counts(self):
        cards = self._cards()
        for dashboard in self:
            for field_name, (model, domain) in cards.items():
                Model = self.env[model]
                dashboard[field_name] = Model.search_count(domain) if Model.has_access('read') else 0

    def action_open_card(self):
        card = self.env.context['card']
        model, domain = self._cards()[card]
        # Les dates doivent être converties en texte pour le navigateur
        domain = [(f, op, str(v) if hasattr(v, 'isoformat') else v) for f, op, v in domain]
        return {
            'type': 'ir.actions.act_window',
            'name': 'Détail',
            'res_model': model,
            'views': [(False, 'list'), (False, 'form')],
            'domain': domain,
        }
