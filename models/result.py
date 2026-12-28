from odoo import fields, models, tools


class SchoolResult(models.Model):
    """Moyennes par module : vue SQL calculée sur les notes publiées."""
    _name = 'school.result'
    _description = 'Résultat par module'
    _auto = False
    _order = 'year_id desc, module_id, student_id'

    student_id = fields.Many2one('school.student', 'Étudiant', readonly=True)
    module_id = fields.Many2one('school.module', 'Module', readonly=True)
    class_id = fields.Many2one('school.class', 'Classe', readonly=True)
    year_id = fields.Many2one('school.academic.year', 'Année', readonly=True)
    average = fields.Float('Moyenne', readonly=True, aggregator='avg', digits=(4, 2))
    is_complete = fields.Boolean('Toutes les évaluations', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW school_result AS (
                SELECT MIN(g.id) AS id,
                       g.student_id,
                       a.module_id,
                       a.class_id,
                       a.year_id,
                       SUM(g.score * s.weight) / SUM(s.weight) AS average,
                       SUM(s.weight) >= 0.999 AS is_complete
                  FROM school_grade g
                  JOIN school_exam e ON e.id = g.exam_id
                  JOIN school_assessment s ON s.id = e.assessment_id
                  JOIN school_teaching_assignment a ON a.id = e.assignment_id
                 WHERE e.state = 'published'
                 GROUP BY g.student_id, a.module_id, a.class_id, a.year_id
            )
        """)