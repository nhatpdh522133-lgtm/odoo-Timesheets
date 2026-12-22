# custom_addons/erp_timesheets_student/__manifest__.py
{
    'name': 'ERP Timesheets Student',
    'version': '19.0.1.0.0',
    'category': 'Services/Timesheets',
    'depends': ['hr_timesheet', 'project'],
    'data': [
        'security/ir.model.access.csv',
        'views/analytic_line_views.xml',
    ],
    'installable': True,
    'application': False,
}