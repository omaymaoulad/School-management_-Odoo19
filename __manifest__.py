{
    'name': 'School Management',
    'summary': 'Gestion d’une établissement scolaire ',
    'description': 'Inscriptions, absences, examens, notes et suivi pédagogique',
    'author': 'Omayma',
    'category': 'Services',
    'version': '19.0.1.0.0',
    'depends': ['base','mail'],
    'data': [        
        'security/groups.xml',
        'security/ir.model.access.csv',
        'security/rules.xml',
        'views/academic_views.xml',
    ],
    'application': True,
    'installable' : True,

}