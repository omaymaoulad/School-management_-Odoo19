
from odoo import api, fields, models
from odoo.exceptions import AccessError


ADMIN = 'school_management.group_school_admin'
SECRETARY = 'school_management.group_school_secretary'
TEACHER = 'school_management.group_school_teacher'
STUDENT = 'school_management.group_school_student'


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

    absence_rate = fields.Float(
        "Mon taux d'absence (%)",
        compute='_compute_absence_rate',
        digits=(5, 1),
    )

    # =========================================================
    # MÉTHODES INITIALES
    # =========================================================

    @api.depends_context('uid')
    def _compute_absence_rate(self):
        student = (
            self.env['school.student'].search(
                [('user_id', '=', self.env.uid)],
                limit=1,
            )
            if self.env.user.has_group(STUDENT)
            else None
        )

        for dashboard in self:
            dashboard.absence_rate = (
                student.absence_rate if student else 0
            )

    @api.model
    def _cards(self):
        today = fields.Date.context_today(self)

        return {
            'students': ('school.student', []),
            'teachers': ('school.teacher', []),
            'exams': ('school.exam', [('date', '>=', today)]),
            'alerts': ('school.absence.alert', []),
            'enrollments': (
                'school.enrollment',
                [('state', '=', 'pending')],
            ),
            'incomplete': (
                'school.student',
                [('file_complete', '=', False)],
            ),
            'justifications': (
                'school.justification',
                [('state', '=', 'submitted')],
            ),
            'results_pending': (
                'school.exam',
                [
                    ('state', '=', 'draft'),
                    ('schedule_state', '=', 'approved'),
                ],
            ),
            'assignments': (
                'school.teaching.assignment',
                [('year_id.is_current', '=', True)],
            ),
            'sessions': (
                'school.session',
                [('date', '>=', today)],
            ),
            'absences': (
                'school.attendance',
                [('status', '=', 'absent')],
            ),
            'results': ('school.result', []),
            'notifications': (
                'school.notification',
                [
                    ('is_read', '=', False),
                    ('user_id', '=', self.env.uid),
                ],
            ),
        }

    @api.depends_context('uid')
    def _compute_counts(self):
        cards = self._cards()

        for dashboard in self:
            for field_name, (model, domain) in cards.items():
                Model = self.env[model]

                dashboard[field_name] = (
                    Model.search_count(domain)
                    if Model.has_access('read')
                    else 0
                )

    def action_open_card(self):
        self.ensure_one()

        card = self.env.context.get('card')
        cards = self._cards()

        if card not in cards:
            raise AccessError("Cette carte n'est pas disponible.")

        model, domain = cards[card]

        domain = [
            (
                field_name,
                operator,
                str(value) if hasattr(value, 'isoformat') else value,
            )
            for field_name, operator, value in domain
        ]

        return {
            'type': 'ir.actions.act_window',
            'name': 'Détail',
            'res_model': model,
            'views': [(False, 'list'), (False, 'form')],
            'domain': domain,
        }

    # =========================================================
    # MÉTHODES COMMUNES POUR LES DASHBOARDS OWL
    # =========================================================

    @api.model
    def _check_dashboard_group(self, group):
        if not self.env.user.has_group(group):
            raise AccessError(
                "Vous n'avez pas accès à ce tableau de bord."
            )

    @api.model
    def _dashboard_count(self, model_name, domain=None):
        Model = self.env[model_name]

        if not Model.has_access('read'):
            return 0

        return Model.search_count(domain or [])

    @api.model
    def _dashboard_chart(
        self,
        model_name,
        field_name,
        title,
        domain=None,
        chart_type='bar',
    ):
        Model = self.env[model_name]

        if not Model.has_access('read'):
            return {
                'title': title,
                'type': chart_type,
                'labels': [],
                'values': [],
            }

        groups = Model._read_group(
            domain or [],
            [field_name],
            ['__count'],
        )

        labels = []
        values = []

        for group_value, count in groups:
            if hasattr(group_value, 'display_name'):
                label = group_value.display_name
            elif group_value:
                label = str(group_value)
            else:
                label = 'Non défini'

            labels.append(label)
            values.append(count)

        return {
            'title': title,
            'type': chart_type,
            'labels': labels,
            'values': values,
            'dataset_label': title,
            'show_legend': chart_type == 'pie',
        }

    @api.model
    def _get_student(self):
        return self.env['school.student'].search(
            [('user_id', '=', self.env.uid)],
            limit=1,
        )

    @api.model
    def _get_teacher(self):
        return self.env['school.teacher'].search(
            [('user_id', '=', self.env.uid)],
            limit=1,
        )

    # =========================================================
    # 1. DASHBOARD ADMINISTRATION
    # =========================================================

    @api.model
    def get_admin_dashboard_data(self):
        self._check_dashboard_group(ADMIN)

        today = fields.Date.context_today(self)

        return {
            'kpis': [
                {
                    'label': 'Étudiants',
                    'value': self._dashboard_count(
                        'school.student',
                    ),
                },
                {
                    'label': 'Enseignants',
                    'value': self._dashboard_count(
                        'school.teacher',
                    ),
                },
                {
                    'label': 'Inscriptions en attente',
                    'value': self._dashboard_count(
                        'school.enrollment',
                        [('state', '=', 'pending')],
                    ),
                },
                {
                    'label': 'Examens à venir',
                    'value': self._dashboard_count(
                        'school.exam',
                        [('date', '>=', today)],
                    ),
                },
                {
                    'label': 'Alertes d’absence',
                    'value': self._dashboard_count(
                        'school.absence.alert',
                    ),
                },
                {
                    'label': 'Dossiers incomplets',
                    'value': self._dashboard_count(
                        'school.student',
                        [('file_complete', '=', False)],
                    ),
                },
            ],

            'charts': [
                self._dashboard_chart(
                    'school.enrollment',
                    'state',
                    'Inscriptions par statut',
                    chart_type='pie',
                ),
                self._dashboard_chart(
                    'school.attendance',
                    'status',
                    'Présences et absences',
                    chart_type='pie',
                ),
                self._dashboard_chart(
                    'school.exam',
                    'state',
                    'Examens par statut',
                    chart_type='bar',
                ),
            ],
        }

    # =========================================================
    # 2. DASHBOARD ENSEIGNANT
    # =========================================================

    @api.model
    def get_teacher_dashboard_data(self):
        self._check_dashboard_group(TEACHER)

        teacher = self._get_teacher()

        if not teacher:
            return {
                'kpis': [],
                'charts': [],
            }

        assignment_domain = [
            ('teacher_id', '=', teacher.id),
        ]

        session_domain = [
            ('teacher_id', '=', teacher.id),
        ]

        attendance_domain = [
            ('session_id.teacher_id', '=', teacher.id),
        ]

        today = fields.Date.context_today(self)

        return {
            'kpis': [
                {
                    'label': 'Mes affectations',
                    'value': self._dashboard_count(
                        'school.teaching.assignment',
                        assignment_domain,
                    ),
                },
                {
                    'label': 'Mes séances à venir',
                    'value': self._dashboard_count(
                        'school.session',
                        session_domain + [
                            ('date', '>=', today),
                            ('state', '=', 'planned'),
                        ],
                    ),
                },
                {
                    'label': 'Mes séances clôturées',
                    'value': self._dashboard_count(
                        'school.session',
                        session_domain + [
                            ('state', '=', 'done'),
                        ],
                    ),
                },
                {
                    'label': 'Absences enregistrées',
                    'value': self._dashboard_count(
                        'school.attendance',
                        attendance_domain + [
                            ('status', '=', 'absent'),
                        ],
                    ),
                },
            ],

            'charts': [
                self._dashboard_chart(
                    'school.session',
                    'state',
                    'Mes séances par statut',
                    session_domain,
                    'pie',
                ),
                self._dashboard_chart(
                    'school.attendance',
                    'status',
                    'Présences et absences de mes étudiants',
                    attendance_domain,
                    'bar',
                ),
            ],
        }

    # =========================================================
    # 3. DASHBOARD ÉTUDIANT
    # =========================================================

    @api.model
    def get_student_dashboard_data(self):
        self._check_dashboard_group(STUDENT)

        student = self._get_student()

        if not student:
            return {
                'kpis': [],
                'charts': [],
            }

        attendance_domain = [
            ('student_id', '=', student.id),
        ]

        justification_domain = [
            ('attendance_id.student_id', '=', student.id),
        ]

        return {
            'kpis': [
                {
                    'label': 'Mes absences',
                    'value': self._dashboard_count(
                        'school.attendance',
                        attendance_domain + [
                            ('status', '=', 'absent'),
                        ],
                    ),
                },
                {
                    'label': 'Mes retards',
                    'value': self._dashboard_count(
                        'school.attendance',
                        attendance_domain + [
                            ('status', '=', 'late'),
                        ],
                    ),
                },
                {
                    'label': 'Mes justifications en attente',
                    'value': self._dashboard_count(
                        'school.justification',
                        justification_domain + [
                            ('state', '=', 'submitted'),
                        ],
                    ),
                },
                {
                    'label': 'Mes résultats',
                    'value': self._dashboard_count(
                        'school.result',
                        [('student_id', '=', student.id)],
                    ),
                },
                {
                    'label': 'Mes notifications non lues',
                    'value': self._dashboard_count(
                        'school.notification',
                        [
                            ('user_id', '=', self.env.uid),
                            ('is_read', '=', False),
                        ],
                    ),
                },
            ],

            'charts': [
                self._dashboard_chart(
                    'school.attendance',
                    'status',
                    'Répartition de mes présences',
                    attendance_domain,
                    'pie',
                ),
                self._dashboard_chart(
                    'school.attendance',
                    'justification_state',
                    'État de mes justifications',
                    attendance_domain + [
                        ('status', '=', 'absent'),
                    ],
                    'bar',
                ),
            ],
        }

    # =========================================================
    # 4. DASHBOARD SECRÉTAIRE GÉNÉRAL
    # =========================================================

    @api.model
    def get_secretary_dashboard_data(self):
        self._check_dashboard_group(SECRETARY)

        today = fields.Date.context_today(self)

        return {
            'kpis': [
                {
                    'label': 'Inscriptions en attente',
                    'value': self._dashboard_count(
                        'school.enrollment',
                        [('state', '=', 'pending')],
                    ),
                },
                {
                    'label': 'Dossiers incomplets',
                    'value': self._dashboard_count(
                        'school.student',
                        [('file_complete', '=', False)],
                    ),
                },
                {
                    'label': 'Justifications à traiter',
                    'value': self._dashboard_count(
                        'school.justification',
                        [('state', '=', 'submitted')],
                    ),
                },
                {
                    'label': 'Examens à venir',
                    'value': self._dashboard_count(
                        'school.exam',
                        [('date', '>=', today)],
                    ),
                },
            ],

            'charts': [
                self._dashboard_chart(
                    'school.enrollment',
                    'state',
                    'Inscriptions par statut',
                    chart_type='pie',
                ),
                self._dashboard_chart(
                    'school.justification',
                    'state',
                    'Justifications par statut',
                    chart_type='bar',
                ),
            ],
        }