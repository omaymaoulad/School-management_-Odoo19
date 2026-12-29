from datetime import date, timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestSchool(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.today = fields.Date.context_today(env['school.academic.year'])
        group = 'school_management.group_school_'
        cls.admin = new_test_user(env, login='t_admin', groups=group + 'admin')
        cls.secretary = new_test_user(env, login='t_sec', groups=group + 'secretary')
        cls.teacher_user = new_test_user(env, login='t_prof', groups=group + 'teacher')
        cls.other_teacher = new_test_user(env, login='t_prof2', groups=group + 'teacher')
        cls.student_user = new_test_user(env, login='t_etu', groups=group + 'student')
        cls.other_student = new_test_user(env, login='t_etu2', groups=group + 'student')

        cls.year = env['school.academic.year'].create({
                'name': 'TEST-YEAR',
                'date_start': cls.today + timedelta(days=1),
                'date_end': cls.today + timedelta(days=365),
        })
        dep = env['school.department'].create({'name': 'Info T', 'code': 'TINF'})
        prog = env['school.program'].create({'name': 'GI T', 'code': 'TGI', 'department_id': dep.id})
        level = env['school.level'].create({'name': 'L1 T'})
        cls.klass = env['school.class'].create({
            'name': 'GI-T', 'program_id': prog.id, 'level_id': level.id})
        cls.module = env['school.module'].create({
            'name': 'Web', 'code': 'TWEB', 'program_id': prog.id, 'level_id': level.id,
            'assessment_ids': [
                Command.create({'name': 'CC', 'assessment_type': 'cc', 'weight': 0.4}),
                Command.create({'name': 'EF', 'assessment_type': 'final', 'weight': 0.6})]})
        teacher = env['school.teacher'].create({
            'name': 'Prof', 'email': 'p@test.ma', 'user_id': cls.teacher_user.id})
        cls.assignment = env['school.teaching.assignment'].create({
            'teacher_id': teacher.id, 'module_id': cls.module.id,
            'class_id': cls.klass.id, 'year_id': cls.year.id})
        cls.students = env['school.student']
        for user in (cls.student_user, cls.other_student):
            student = env['school.student'].create({
                'name': user.name, 'email': user.login, 'user_id': user.id})
            env['school.enrollment'].create({
                'student_id': student.id, 'year_id': cls.year.id, 'program_id': prog.id,
                'level_id': level.id, 'class_id': cls.klass.id,
            }).with_user(cls.admin).action_validate()
            cls.students += student
        cls.student, cls.student2 = cls.students

    def _session(self, day, status='absent'):
        session = self.env['school.session'].create({
            'assignment_id': self.assignment.id,
            'date': self.today + timedelta(days=day + 1), 'room': 'B12'})
        session = session.with_user(self.teacher_user)
        session.action_load_students()
        line = session.attendance_ids.filtered(lambda a: a.student_id == self.student)
        line.status = status
        session.action_close()
        return line.sudo()

    def _alert(self):
        return self.env['school.absence.alert'].search([('student_id', '=', self.student.id)])

    def test_alert_only_above_threshold(self):
        for day in range(3):
            self._session(day)
        self.assertFalse(self._alert())
        self._session(3)
        self.assertEqual(self._alert().absence_count, 4)
        self.assertTrue(self.env['school.notification'].search([
            ('user_id', '=', self.student_user.id), ('notification_type', '=', 'absence')]))

    def test_justification_workflow(self):
        line = self._session(0)
        justification = self.env['school.justification'].with_user(self.student_user).create({
            'attendance_id': line.id, 'reason': 'Maladie', 'document': 'aGVsbG8='})
        with self.assertRaises(AccessError):
            justification.write({'state': 'accepted'})
        justification.action_submit()
        with self.assertRaises(AccessError):
            justification.action_accept()
        justification.with_user(self.secretary).action_accept()
        self.assertEqual(line.justification_state, 'accepted')
        self.assertEqual(line.status, 'absent', "L'absence reste dans l'historique")
        student = self.student.with_user(self.student_user)
        self.assertEqual((student.absence_total, student.absence_justified,
                          student.absence_unjustified), (1, 1, 0))

    def test_forged_state_refused(self):
        line = self._session(0)
        with self.assertRaises(AccessError):
            self.env['school.justification'].with_user(self.student_user).with_context(
                default_state='accepted').create({'attendance_id': line.id, 'reason': 'x'})

    def test_cannot_justify_other_student(self):
        line = self._session(0)
        with self.assertRaises(AccessError):
            self.env['school.justification'].with_user(self.other_student).create({
                'attendance_id': line.id, 'reason': 'x'})

    def test_absence_rate(self):
        self._session(0)
        self._session(1, status='present')
        self.assertEqual(self.student.with_user(self.student_user).absence_rate, 50)

    def test_isolation(self):
        self._session(0)
        Student = self.env['school.student']
        self.assertEqual(Student.with_user(self.student_user).search([]), self.student)
        self.assertFalse(self.env['school.attendance'].with_user(self.other_teacher).search([]))
        with self.assertRaises(AccessError):
            self.student2.with_user(self.student_user).read(['name'])
        with self.assertRaises(AccessError):
            self.student.with_user(self.teacher_user).read(['national_id'])
        with self.assertRaises(AccessError):
            self.student.with_user(self.secretary).write({'name': 'Autre'})

    def _approved_exam(self, index):
        """L'enseignant programme, l'administration valide."""
        exam = self.env['school.exam'].with_user(self.teacher_user).create({
            'name': 'Examen %s' % index, 'assignment_id': self.assignment.id,
            'assessment_id': self.module.assessment_ids[index].id,
            'date': self.today + timedelta(days=10 + index), 'room': 'B12'})
        exam.action_schedule_submit()
        exam.with_user(self.admin).action_schedule_approve()
        exam.action_load_students()
        return exam

    def test_grades_and_average(self):
        exams = []
        for index, score in ((0, 10), (1, 15)):
            exam = self._approved_exam(index)
            for grade in exam.grade_ids:
                grade.score = score
            exams.append(exam)
        Grade = self.env['school.grade'].with_user(self.student_user)
        self.assertFalse(Grade.search([]), "Invisible avant publication")
        for exam in exams:
            exam.action_publish()
        with self.assertRaises(AccessError):
            exams[0].grade_ids[0].write({'score': 20})
        self.env.flush_all()
        result = self.env['school.result'].with_user(self.student_user).search([])
        self.assertEqual(len(result), 1)
        self.assertAlmostEqual(result.average, 13.0)
        self.assertTrue(result.is_complete)

    def test_publish_requires_all_grades(self):
        exam = self._approved_exam(0)
        with self.assertRaises(UserError):
            exam.action_publish()

    def test_exam_conflict(self):
        self._approved_exam(0)  # le 2031-01-10 à 9h, salle B12
        other = self.env['school.exam'].with_user(self.teacher_user).create({
            'name': 'Autre', 'assignment_id': self.assignment.id,
            'assessment_id': self.module.assessment_ids[1].id,
            'date': self.today + timedelta(days=10), 'room': 'B12'})
        with self.assertRaises(UserError):
            other.action_schedule_submit()

    def test_dashboards_open_for_each_role(self):
        for role, user in (('admin', self.admin), ('secretary', self.secretary),
                           ('teacher', self.teacher_user), ('student', self.student_user)):
            view = 'school_management.view_dashboard_' + role
            with Form(self.env['school.dashboard'].with_user(user), view=view) as dashboard:
                self.assertGreaterEqual(dashboard.notifications, 0)

    def test_academic_year_rejects_past_and_today(self):
        for index, invalid_date in enumerate((self.today - timedelta(days=1),self.today,)):
            with self.assertRaises(ValidationError):
                self.env['school.academic.year'].create({
                'name': 'INVALID-START-%s' % index,
                'date_start': invalid_date,
                'date_end': self.today + timedelta(days=365),
                })

            with self.assertRaises(ValidationError):
                self.env['school.academic.year'].create({
                'name': 'INVALID-END-%s' % index,
                'date_start': self.today + timedelta(days=1),
                'date_end': invalid_date,
            })
    def test_exam_period_rejects_past_and_today(self):
        for index, invalid_date in enumerate((self.today - timedelta(days=1),self.today,)):
            with self.assertRaises(ValidationError):
                self.env['school.exam.period'].create({
                    'name': 'INVALID-START-%s' % index,
                    'year_id': self.year.id,
                    'date_start': invalid_date,
                    'date_end': self.today + timedelta(days=30),
                })

            with self.assertRaises(ValidationError):
                self.env['school.exam.period'].create({
                    'name': 'INVALID-END-%s' % index,
                    'year_id': self.year.id,
                    'date_start': self.today + timedelta(days=1),
                    'date_end': invalid_date,
                })
    def test_exam_rejects_past_and_today(self):
        for index, invalid_date in enumerate((self.today - timedelta(days=1),self.today,)):
            with self.assertRaises(ValidationError):
                self.env['school.exam'].with_user(self.teacher_user).create({
                    'name': 'INVALID-EXAM-%s' % index,
                    'assignment_id': self.assignment.id,
                    'assessment_id': self.module.assessment_ids[index].id,
                    'date': invalid_date,
                    'room': 'B12',
                })
    def test_session_rejects_past_and_today(self):
        for invalid_date in (self.today - timedelta(days=1),self.today,):
            with self.assertRaises(ValidationError):
                self.env['school.session'].create({
                    'assignment_id': self.assignment.id,
                    'date': invalid_date,
                    'room': 'B12',
                })