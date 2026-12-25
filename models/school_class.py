from odoo import fields, models

class SchoolClass(models.Model):
    _name = 'school.class'
    _description = 'Classe'
    _order = 'name'
    _name_uniq = models.Constraint('UNIQUE(name)', 'Cette classe existe déjà.')
    
    name = fields.Char('Nom', required=True)
    program_id = fields.Many2one('school.program', 'Filière', required=True)
    level_id = fields.Many2one('school.level', 'Niveau', required=True)
    capacity = fields.Integer('Capacité', default=30)
    student_ids = fields.One2many('school.student', 'class_id', 'Étudiants')
    assignment_ids = fields.One2many('school.teaching.assignment', 'class_id', 'Affectations')

   