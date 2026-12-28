from datetime import timedelta

from odoo import fields, models
from odoo.exceptions import UserError


class SchoolGenerateSessions(models.TransientModel):
    _name = 'school.generate.sessions'
    _description = 'Générer des séances hebdomadaires'

    assignment_id = fields.Many2one('school.teaching.assignment', 'Affectation', required=True)
    first_date = fields.Date('Première séance', required=True)
    weeks = fields.Integer('Nombre de semaines', default=12, required=True)
    start_hour = fields.Float('Début', default=8.5, required=True)
    end_hour = fields.Float('Fin', default=10.5, required=True)
    room = fields.Char('Salle', required=True)

    def action_generate(self):
        self.ensure_one()
        if not 1 <= self.weeks <= 40:
            raise UserError("Choisissez entre 1 et 40 semaines.")
        self.env['school.session'].create([{
            'assignment_id': self.assignment_id.id,
            'date': self.first_date + timedelta(weeks=i),
            'start_hour': self.start_hour,
            'end_hour': self.end_hour,
            'room': self.room,
        } for i in range(self.weeks)])
        return {'type': 'ir.actions.act_window_close'}
