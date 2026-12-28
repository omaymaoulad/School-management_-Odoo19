from odoo import api, fields, models
from odoo.exceptions import AccessError


class SchoolNotification(models.Model):
    _name = 'school.notification'
    _description = 'Notification'
    _order = 'create_date desc, id desc'

    name = fields.Char('Titre', required=True)
    message = fields.Text('Message')
    user_id = fields.Many2one('res.users', 'Destinataire', required=True, index=True, ondelete='cascade')
    notification_type = fields.Selection([
        ('absence', 'Absence'),
        ('justification', 'Justification'),
        ('grade', 'Notes'),
        ('exam', 'Examen'),
        ('enrollment', 'Inscription'),
        ('timetable', 'Emploi du temps'),
    ], 'Type', required=True)
    is_read = fields.Boolean('Lue')

    @api.model
    def _notify(self, users, title, message, notification_type):
        """Crée une notification par utilisateur.

        La méthode commence par _ : elle ne peut pas être appelée depuis le
        navigateur. sudo() est donc sans risque ici.
        """
        self.sudo().create([{
            'name': title,
            'message': message,
            'user_id': user.id,
            'notification_type': notification_type,
        } for user in users])

    def write(self, vals):
        if not self.env.su and set(vals) - {'is_read'}:
            raise AccessError("Vous pouvez seulement marquer une notification comme lue.")
        return super().write(vals)

    def action_mark_read(self):
        self.write({'is_read': True})
