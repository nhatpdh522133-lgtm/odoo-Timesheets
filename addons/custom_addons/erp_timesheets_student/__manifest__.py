{
    'name': 'ERP Timesheets Student',
    'version': '19.0.1.0.0',
    'author': 'group',
    'license': 'LGPL-3',
    'category': 'Services/Timesheets',
    'depends': [
        'base',
        'hr_timesheet',
        'project',
    ],
    'data': [
        'security/groups.xml',
        'security/ir.model.access.csv',
        'security/rules.xml',
        'views/analytic_line_views.xml',
        'views/timer_views.xml',
        'views/adjustment_views.xml',
    ],
    'installable': True,
    'application': False,
}
