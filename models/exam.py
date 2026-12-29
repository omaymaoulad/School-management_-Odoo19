from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

ADMIN = 'school_management.group_school_admin'
# Champs de programmation : verrouillés après soumission
SCHEDULE_FIELDS = {'name', 'assignment_id', 'assessment_id', 'period_id',
                   'date', 'start_hour', 'duration', 'room'}
# Champs écrits uniquement par les boutons
WORKFLOW_FIELDS = {'state', 'schedule_state', 'decided_by', 'decision_date'}


class SchoolExamPeriod(models.Model):
    _name = 'school.exam.period'
    _description = "Période d'examens"

    name = fields.Char('Nom', required=True)
    year_id = fields.Many2one('school.academic.year', 'Année', required=True)
    date_start = fields.Date('Début', required=True)
    date_end = fields.Date('Fin', required=True)

    @api.constrains('date_start', 'date_end')
    def _check_period_dates(self):
        today = fields.Date.context_today(self)
        for period in self:
            if period.date_start <= today:
                raise ValidationError(
                    "La date de début de la période doit être postérieure à aujourd'hui."
                )
            if period.date_end <= today:
                raise ValidationError(
                    "La date de fin de la période doit être postérieure à aujourd'hui."
                )
            if period.date_end <= period.date_start:
                raise ValidationError(
                    "La date de fin doit être après la date de début."
                )


class SchoolExam(models.Model):
    _name = 'school.exam'
    _description = 'Examen'
    _order = 'date desc'

    name = fields.Char('Intitulé', required=True)
    assignment_id = fields.Many2one('school.teaching.assignment', 'Affectation', required=True,
                                    ondelete='restrict')
    teacher_id = fields.Many2one(related='assignment_id.teacher_id', store=True)
    module_id = fields.Many2one(related='assignment_id.module_id', store=True)
    class_id = fields.Many2one(related='assignment_id.class_id', store=True)
    year_id = fields.Many2one(related='assignment_id.year_id', store=True)
    assessment_id = fields.Many2one('school.assessment', 'Évaluation', required=True,
                                    domain="[('module_id', '=', module_id)]", ondelete='restrict')
    period_id = fields.Many2one('school.exam.period', 'Période')
    date = fields.Date('Date', required=True)
    start_hour = fields.Float('Heure', default=9.0)
    duration = fields.Float('Durée (h)', default=2.0)
    room = fields.Char('Salle', required=True)
    # En minutes pour comparer les horaires sans erreur d'arrondi
    start_minute = fields.Integer(compute='_compute_minutes', store=True)
    end_minute = fields.Integer(compute='_compute_minutes', store=True)

    schedule_state = fields.Selection([
        ('draft', 'Brouillon'),
        ('submitted', 'Soumise'),
        ('approved', 'Validée'),
        ('refused', 'Refusée'),
    ], 'Programmation', default='draft', required=True, copy=False)
    refusal_reason = fields.Text('Motif du refus', copy=False)
    decided_by = fields.Many2one('res.users', 'Décidé par', readonly=True, copy=False)
    decision_date = fields.Datetime('Date de décision', readonly=True, copy=False)
    conflict_info = fields.Text('Conflits', compute='_compute_conflict_info')

    state = fields.Selection([
        ('draft', 'Saisie des notes'),
        ('published', 'Publiées'),
    ], 'Statut des notes', default='draft', required=True, copy=False)
    grade_ids = fields.One2many('school.grade', 'exam_id', 'Notes')

    _uniq = models.Constraint('UNIQUE(assignment_id, assessment_id)',
                              'Un examen existe déjà pour cette évaluation et cette classe.')

    @api.depends('start_hour', 'duration')
    def _compute_minutes(self):
        for rec in self:
            rec.start_minute = round(rec.start_hour * 60)
            rec.end_minute = rec.start_minute + round(rec.duration * 60)

    @api.constrains('start_hour', 'duration')
    def _check_hours(self):
        for rec in self:
            if rec.start_hour < 0 or rec.duration <= 0 or rec.start_hour + rec.duration > 24:
                raise ValidationError("Horaire ou durée invalide.")

    @api.constrains('assessment_id', 'assignment_id')
    def _check_assessment(self):
        for rec in self:
            if rec.assessment_id.module_id != rec.module_id:
                raise ValidationError("L'évaluation n'appartient pas à ce module.")

    @api.constrains('date', 'period_id')
    def _check_period(self):
        for rec in self.filtered('period_id'):
            if not rec.period_id.date_start <= rec.date <= rec.period_id.date_end:
                raise ValidationError("La date doit être dans la période d'examens.")

    @api.constrains('date', 'start_hour', 'duration', 'room')
    def _check_room_conflict(self):
        for rec in self:
            # Vérifier les horaires
            if not 0 <= rec.start_hour < 24:
                raise ValidationError("L'heure de début est invalide.")

            if rec.duration <= 0 or rec.start_hour + rec.duration > 24:
                raise ValidationError("La durée de l'examen est invalide.")

            # Calculer l'heure de fin
            end_hour = rec.start_hour + rec.duration

            # Rechercher un autre examen dans la même salle
            conflicts = self.sudo().search([
                ('id', '!=', rec.id),
                ('date', '=', rec.date),
                ('room', '=ilike', rec.room.strip()),
                ('start_hour', '<', end_hour),
                ('start_hour', '>', -1),
            ])

            for exam in conflicts:
                exam_end = exam.start_hour + exam.duration

                if exam_end > rec.start_hour:
                    raise ValidationError(
                        "Conflit de salle ! La salle %s est déjà réservée "
                        "pour l'examen '%s' le %s, de %.2f à %.2f."
                        % (
                            rec.room,
                            exam.name,
                            exam.date,
                            exam.start_hour,
                            exam_end
                        )
                    )
    @api.constrains('date')
    def _check_exam_date(self):
        today = fields.Date.context_today(self)
        for exam in self:
            if exam.date <= today:
                raise ValidationError(
                    "La date de l'examen doit être postérieure à aujourd'hui."
                )
    # ---------- Détection des conflits ----------

    def _find_conflicts(self, states):
        """Examens au même moment avec même classe, salle ou enseignant."""
        self.ensure_one()
        rec = self.sudo()
        if not (rec.date and rec.assignment_id):
            return rec.browse()
        criteria = [('class_id', '=', rec.class_id.id),
                    ('teacher_id', '=', rec.teacher_id.id)]
        if rec.room:
            criteria.append(('room', '=ilike', rec.room))
        domain = [('id', 'not in', rec._origin.ids),
                  ('date', '=', rec.date),
                  ('schedule_state', 'in', states),
                  ('start_minute', '<', rec.end_minute),
                  ('end_minute', '>', rec.start_minute)]
        domain += ['|'] * (len(criteria) - 1) + criteria
        return rec.search(domain)

    def _describe_conflicts(self, others):
        self.ensure_one()
        rec = self.sudo()
        lines = []
        for other in others:
            reasons = []
            if other.class_id == rec.class_id:
                reasons.append('même classe')
            if rec.room and (other.room or '').lower() == rec.room.lower():
                reasons.append('même salle')
            if other.teacher_id == rec.teacher_id:
                reasons.append('même enseignant')
            lines.append('%s (%s, salle %s) : %s' % (
                other.name, other.class_id.name, other.room or '?', ', '.join(reasons)))
        return '\n'.join(lines)

    @api.depends('date', 'start_hour', 'duration', 'room', 'assignment_id', 'schedule_state')
    def _compute_conflict_info(self):
        for rec in self:
            others = rec._find_conflicts(['submitted', 'approved'])
            rec.conflict_info = rec._describe_conflicts(others) or False

    def _check_no_conflict(self):
        for rec in self:
            others = rec._find_conflicts(['approved'])
            if others:
                raise UserError("Conflit avec un examen déjà validé :\n%s"
                                % rec._describe_conflicts(others))

    # ---------- Protections ----------

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if not self.env.su and any(
                r.state != 'draft' or r.schedule_state != 'draft' or r.decided_by
                for r in records):
            raise AccessError("Un examen doit être créé en brouillon.")
        return records

    def write(self, vals):
        if not self.env.su:
            is_admin = self.env.user.has_group(ADMIN)
            if WORKFLOW_FIELDS & set(vals):
                raise AccessError("Utilisez les boutons du workflow.")
            if 'refusal_reason' in vals and not is_admin:
                raise AccessError("Seule l'administration rédige le motif du refus.")
            if SCHEDULE_FIELDS & set(vals) and any(
                    e.schedule_state not in ('draft', 'refused') for e in self):
                raise AccessError("La programmation est verrouillée.")
            if 'assignment_id' in vals and any(e.grade_ids for e in self):
                raise AccessError("Des notes existent : l'affectation n'est plus modifiable.")
            if not is_admin and any(e.state != 'draft' for e in self):
                raise AccessError("Cet examen n'est plus modifiable.")
        return super().write(vals)

    def _check_owner(self):
        self.check_access('read')
        if self.env.su or self.env.user.has_group(ADMIN):
            return
        if any(e.teacher_id.sudo().user_id != self.env.user for e in self):
            raise AccessError("Vous ne pouvez agir que sur vos examens.")

    def _require_admin(self):
        if not self.env.user.has_group(ADMIN):
            raise AccessError("Réservé à l'administration.")

    def _require_approved(self):
        if any(e.schedule_state != 'approved' for e in self):
            raise UserError("La programmation doit d'abord être validée.")

    # ---------- Circuit 1 : programmation ----------

    def action_schedule_submit(self):
        self._check_owner()
        for exam in self:
            if exam.schedule_state not in ('draft', 'refused'):
                raise UserError("La programmation est déjà soumise.")
            if not exam.room:
                raise UserError("Indiquez la salle.")
        self._check_no_conflict()
        self.sudo().write({'schedule_state': 'submitted', 'refusal_reason': False,
                           'decided_by': False, 'decision_date': False})
        admins = self.env.ref(ADMIN).sudo().all_user_ids
        for exam in self:
            self.env['school.notification']._notify(
                admins, 'Examen à valider', '%s le %s' % (exam.name, exam.date), 'exam')

    def action_schedule_approve(self):
        self._require_admin()
        for exam in self:
            if exam.schedule_state != 'submitted':
                raise UserError("Seule une programmation soumise peut être validée.")
            # Un par un : le suivant tient compte du précédent
            exam._check_no_conflict()
            exam.sudo().write({'schedule_state': 'approved', 'decided_by': self.env.uid,
                               'decision_date': fields.Datetime.now()})
            students = exam.sudo().assignment_id._get_students()
            self.env['school.notification']._notify(
                students.user_id | exam.sudo().teacher_id.user_id, 'Examen programmé',
                '%s le %s, salle %s' % (exam.name, exam.date, exam.room), 'exam')

    def action_schedule_refuse(self):
        """Refuse une demande, ou annule une programmation déjà validée."""
        self._require_admin()
        for exam in self:
            if exam.schedule_state not in ('submitted', 'approved') or exam.state != 'draft':
                raise UserError("Cette programmation ne peut plus être refusée.")
            if not exam.refusal_reason:
                raise UserError("Indiquez le motif du refus.")
        self.sudo().write({'schedule_state': 'refused', 'decided_by': self.env.uid,
                           'decision_date': fields.Datetime.now()})
        for exam in self:
            self.env['school.notification']._notify(
                exam.sudo().teacher_id.user_id, 'Examen refusé',
                '%s : %s' % (exam.name, exam.refusal_reason), 'exam')
    # ---------- Circuit 2 : notes (enseignant seul) ----------
    def _check_teacher(self):
        self.check_access('read')
        if self.env.su:
            return
        if any(e.teacher_id.sudo().user_id != self.env.user for e in self):
            raise AccessError("Les notes sont gérées par l'enseignant de l'examen.")

    def action_load_students(self):
        self._check_teacher()
        self._require_approved()
        for exam in self:
            if exam.state != 'draft':
                raise UserError("Les notes sont déjà publiées.")
            missing = exam.assignment_id._get_students() - exam.grade_ids.student_id
            self.env['school.grade'].create([
                {'exam_id': exam.id, 'student_id': student.id} for student in missing])

    def action_publish(self):
        self._check_teacher()
        self._require_approved()
        for exam in self:
            if exam.state != 'draft':
                raise UserError("Les notes sont déjà publiées.")
            if not exam.grade_ids or not all(exam.grade_ids.mapped('is_graded')):
                raise UserError("Toutes les notes doivent être saisies.")
        self.sudo().write({'state': 'published'})
        for exam in self:
            self.env['school.notification']._notify(
                exam.sudo().grade_ids.student_id.user_id, 'Notes publiées',
                '%s - %s' % (exam.module_id.name, exam.name), 'grade')

    def action_reset(self):
        """L'enseignant rouvre ses notes pour corriger une erreur."""
        self._check_teacher()
        self.sudo().write({'state': 'draft'})
    @api.model
    def _cron_exam_reminder(self):
        """Rappel 3 jours avant un examen validé."""
        target = fields.Date.context_today(self) + timedelta(days=3)
        for exam in self.sudo().search([('date', '=', target),
                                        ('schedule_state', '=', 'approved')]):
            users = exam.assignment_id._get_students().sudo().user_id | exam.teacher_id.user_id
            self.env['school.notification']._notify(
                users, 'Examen prochain', '%s le %s, salle %s' % (
                    exam.name, exam.date, exam.room or '?'), 'exam')