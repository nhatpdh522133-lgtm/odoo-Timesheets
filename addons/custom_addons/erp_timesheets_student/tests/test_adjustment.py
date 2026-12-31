from datetime import datetime

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged("post_install", "-at_install")
class TestTimesheetAdjustment(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company_a = cls.env.company
        company_vals = {"name": "Company B Adj Test"}
        for lead_field in ("security_lead", "po_lead", "manufacturing_lead"):
            if lead_field in cls.env["res.company"]._fields:
                company_vals[lead_field] = 0.0
        cls.company_b = cls.env["res.company"].create(company_vals)

        cls.user_emp_a = new_test_user(
            cls.env,
            login="adj_emp_a",
            groups="erp_timesheets_student.group_ts_employee",
            company_id=cls.company_a.id,
            company_ids=[(6, 0, [cls.company_a.id])],
        )
        cls.user_emp_a2 = new_test_user(
            cls.env,
            login="adj_emp_a2",
            groups="erp_timesheets_student.group_ts_employee",
            company_id=cls.company_a.id,
            company_ids=[(6, 0, [cls.company_a.id])],
        )
        cls.user_pm_a = new_test_user(
            cls.env,
            login="adj_pm_a",
            groups="erp_timesheets_student.group_ts_pm",
            company_id=cls.company_a.id,
            company_ids=[(6, 0, [cls.company_a.id])],
        )
        cls.user_pm_other = new_test_user(
            cls.env,
            login="adj_pm_other",
            groups="erp_timesheets_student.group_ts_pm",
            company_id=cls.company_a.id,
            company_ids=[(6, 0, [cls.company_a.id])],
        )
        cls.user_aggregator = new_test_user(
            cls.env,
            login="adj_aggregator",
            groups="erp_timesheets_student.group_ts_aggregator",
            company_id=cls.company_a.id,
            company_ids=[(6, 0, [cls.company_a.id])],
        )
        cls.user_emp_b = new_test_user(
            cls.env,
            login="adj_emp_b",
            groups="erp_timesheets_student.group_ts_employee",
            company_id=cls.company_b.id,
            company_ids=[(6, 0, [cls.company_b.id])],
        )

        cls.emp_a = cls.env["hr.employee"].create({
            "name": "NV A Adj",
            "user_id": cls.user_emp_a.id,
            "company_id": cls.company_a.id,
        })
        cls.emp_a2 = cls.env["hr.employee"].create({
            "name": "NV A2 Adj",
            "user_id": cls.user_emp_a2.id,
            "company_id": cls.company_a.id,
        })
        cls.emp_b = cls.env["hr.employee"].create({
            "name": "NV B Adj",
            "user_id": cls.user_emp_b.id,
            "company_id": cls.company_b.id,
        })

        cls.project_a = cls.env["project.project"].create({
            "name": "Dự án A Adj",
            "allow_timesheets": True,
            "user_id": cls.user_pm_a.id,
            "company_id": cls.company_a.id,
        })
        cls.project_b = cls.env["project.project"].create({
            "name": "Dự án B Adj",
            "allow_timesheets": True,
            "company_id": cls.company_b.id,
        })
        cls.task_a = cls.env["project.task"].create({
            "name": "Task A Adj",
            "project_id": cls.project_a.id,
            "user_ids": [(6, 0, [cls.user_emp_a.id])],
        })
        cls.task_b = cls.env["project.task"].create({
            "name": "Task B Adj",
            "project_id": cls.project_b.id,
            "user_ids": [(6, 0, [cls.user_emp_b.id])],
        })

    def _create_approved_8h_line(self, date_day=10):
        line = self.env["account.analytic.line"].with_user(self.user_emp_a).create({
            "name": "Xây dựng chức năng đăng nhập",
            "project_id": self.project_a.id,
            "task_id": self.task_a.id,
            "employee_id": self.emp_a.id,
            "ts_start_datetime": datetime(2026, 12, date_day, 8, 0, 0),
            "ts_end_datetime": datetime(2026, 12, date_day, 16, 0, 0),
            "company_id": self.company_a.id,
        })
        line.with_user(self.user_emp_a).action_submit(expected_version=1)
        line.with_user(self.user_pm_a).action_approve(expected_version=2)
        return line

    def test_01_adjust_8h_to_6h_keeps_original_and_delta(self):
        """T11: Ca 8h xuống 6h giữ nguyên bản gốc, lý do, người thao tác, chênh lệch và tham chiếu hóa đơn"""
        line = self._create_approved_8h_line(10)
        self.assertAlmostEqual(line.unit_amount, 8.0, places=2)

        Adj = self.env["erp.timesheet.adjustment"].with_user(self.user_emp_a)
        adj = Adj.create({
            "name": "Điều chỉnh ca đăng nhập",
            "timesheet_id": line.id,
            "adjusted_hours": 6.0,
            "reason": "Trừ 2h nghỉ đột xuất",
            "invoice_ref": "INV/2026/00002",
        })

        self.assertEqual(adj.state, "draft")
        self.assertAlmostEqual(adj.original_hours, 8.0, places=2)
        self.assertAlmostEqual(adj.adjusted_hours, 6.0, places=2)
        self.assertAlmostEqual(adj.delta_hours, -2.0, places=2)
        self.assertEqual(adj.requested_by_id, self.user_emp_a)
        self.assertEqual(adj.invoice_ref, "INV/2026/00002")
        self.assertTrue(adj.has_invoice_ref)

        adj.action_submit(expected_version=1)
        self.assertEqual(adj.state, "submitted")
        self.assertEqual(adj.version, 2)

        adj.with_user(self.user_pm_a).action_approve(expected_version=2, note="Đã đối soát chứng từ")
        self.assertEqual(adj.state, "approved")
        self.assertEqual(adj.approved_by_id, self.user_pm_a)
        self.assertTrue(adj.acted_at)

        # Bản gốc trên account.analytic.line phải giữ nguyên 8.0h
        line.invalidate_recordset()
        self.assertAlmostEqual(line.unit_amount, 8.0, places=2)
        self.assertAlmostEqual(line.ts_adjusted_delta, -2.0, places=2)
        self.assertAlmostEqual(line.ts_effective_hours, 6.0, places=2)

    def test_02_validation_rules(self):
        """T11: Chặn sửa dòng draft, giờ âm, không đổi giờ, và thiếu lý do"""
        draft_line = self.env["account.analytic.line"].with_user(self.user_emp_a).create({
            "name": "Dòng nháp",
            "project_id": self.project_a.id,
            "task_id": self.task_a.id,
            "employee_id": self.emp_a.id,
            "unit_amount": 4.0,
        })
        Adj = self.env["erp.timesheet.adjustment"].with_user(self.user_emp_a)
        with self.assertRaises(ValidationError):
            Adj.create({
                "timesheet_id": draft_line.id,
                "adjusted_hours": 3.0,
                "reason": "Thử điều chỉnh dòng nháp",
            })

        approved_line = self._create_approved_8h_line(11)
        with self.assertRaises(ValidationError):
            Adj.create({
                "timesheet_id": approved_line.id,
                "adjusted_hours": -1.0,
                "reason": "Giờ âm",
            })
        with self.assertRaises(ValidationError):
            Adj.create({
                "timesheet_id": approved_line.id,
                "adjusted_hours": 8.0,
                "reason": "Không đổi giờ",
            })
        with self.assertRaises(ValidationError):
            Adj.create({
                "timesheet_id": approved_line.id,
                "adjusted_hours": 6.0,
                "reason": "   ",
            })

    def test_03_permissions_and_multi_company(self):
        """T11: Kiểm tra quyền nhân viên, PM theo dự án, Aggregator chỉ đọc và cô lập công ty"""
        line = self._create_approved_8h_line(12)
        Adj = self.env["erp.timesheet.adjustment"]

        # Nhân viên khác không được tạo yêu cầu cho dòng của NV A
        with self.assertRaises(AccessError):
            Adj.with_user(self.user_emp_a2).create({
                "timesheet_id": line.id,
                "adjusted_hours": 6.0,
                "reason": "Tạo hộ trái phép",
            })

        adj = Adj.with_user(self.user_emp_a).create({
            "timesheet_id": line.id,
            "adjusted_hours": 6.0,
            "reason": "Điều chỉnh hợp lệ",
        })
        adj.with_user(self.user_emp_a).action_submit(expected_version=1)

        # Aggregator đọc được nhưng không được sửa hoặc duyệt
        read_res = adj.with_user(self.user_aggregator).read(["delta_hours", "reason"])
        self.assertAlmostEqual(read_res[0]["delta_hours"], -2.0, places=2)
        with self.assertRaises(AccessError):
            adj.with_user(self.user_aggregator).action_approve(expected_version=2)

        # PM khác dự án không được duyệt
        with self.assertRaises(AccessError):
            adj.with_user(self.user_pm_other).action_approve(expected_version=2)

        # Nhân viên công ty B không đọc được phiếu công ty A
        with self.assertRaises(AccessError):
            adj.with_user(self.user_emp_b).read(["reason"])

    def test_04_optimistic_lock_reject_and_immutability(self):
        """T11: Chống ghi đè version, từ chối bắt buộc lý do, chặn sửa/xóa sau duyệt"""
        line = self._create_approved_8h_line(13)
        adj = self.env["erp.timesheet.adjustment"].with_user(self.user_emp_a).create({
            "timesheet_id": line.id,
            "adjusted_hours": 6.0,
            "reason": "Giảm 2h",
        })
        adj.with_user(self.user_emp_a).action_submit(expected_version=1)

        # Từ chối thiếu lý do bị chặn
        with self.assertRaises(ValidationError):
            adj.with_user(self.user_pm_a).action_reject(reason=" ", expected_version=2)

        # Sai version bị chặn
        with self.assertRaises(ValidationError):
            adj.with_user(self.user_pm_a).action_approve(expected_version=1)

        # Từ chối hợp lệ -> sửa và nộp lại -> duyệt
        adj.with_user(self.user_pm_a).action_reject(reason="Cần bổ sung mã hóa đơn", expected_version=2)
        self.assertEqual(adj.state, "rejected")
        adj.with_user(self.user_emp_a).write({"invoice_ref": "INV/2026/00009"})
        adj.with_user(self.user_emp_a).action_submit()
        adj.with_user(self.user_pm_a).action_approve()

        # Phiếu đã duyệt không thể sửa hoặc xóa
        with self.assertRaises(ValidationError):
            adj.with_user(self.user_emp_a).write({"reason": "Sửa lén"})
        with self.assertRaises(ValidationError):
            adj.with_user(self.user_emp_a).unlink()

    def test_05_prevent_concurrent_pending_adjustments(self):
        """T11: Chặn gửi đồng thời 2 yêu cầu chờ duyệt trên cùng 1 dòng giờ công"""
        line = self._create_approved_8h_line(14)
        Adj = self.env["erp.timesheet.adjustment"].with_user(self.user_emp_a)
        a1 = Adj.create({"timesheet_id": line.id, "adjusted_hours": 6.0, "reason": "Yêu cầu 1"})
        a2 = Adj.create({"timesheet_id": line.id, "adjusted_hours": 5.0, "reason": "Yêu cầu 2"})
        a1.action_submit()
        with self.assertRaises(ValidationError):
            a2.action_submit()
