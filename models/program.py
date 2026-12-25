from odoo import fields, models

class SchoolProgram(models.Model):
    _name = 'school.program'
    _description = 'Filière'
    _order = 'name'
    _code_uniq = models.Constraint('UNIQUE(code)', 'Ce code de filière existe déjà.')
    name = fields.Char('Nom', required=True)
    code = fields.Char('Code', required=True)
    department_id = fields.Many2one('school.department', 'Département', required=True)
    module_ids = fields.Many2many('school.module',string='Modules')

    
