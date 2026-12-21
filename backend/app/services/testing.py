import hashlib

from defusedxml import ElementTree
from sqlalchemy import select

from app.core.timeutil import parse_timestamp
from app.models import TestCase, TestExecution, TestSuite, utcnow


def ingest_junit(db, project_id, data: bytes) -> dict:
    try:
        root = ElementTree.fromstring(data)
    except Exception:
        raise ValueError("Invalid or unsafe XML")
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    label = hashlib.sha256(data).hexdigest()
    if db.scalar(select(TestExecution.id).join(TestCase).join(TestSuite)
                 .where(TestSuite.project_id == project_id, TestExecution.run_label == label).limit(1)):
        raise FileExistsError("This report was already uploaded")
    count = 0
    for node in suites:
        name = node.get("name", "unnamed")[:300]
        suite = db.scalar(select(TestSuite).where(TestSuite.project_id == project_id, TestSuite.name == name))
        if not suite:
            suite = TestSuite(project_id=project_id, name=name)
            db.add(suite)
            db.flush()
        when = parse_timestamp(node.get("timestamp")) or utcnow()
        for tc in node.findall("testcase"):
            cls, tname = tc.get("classname", "")[:400], tc.get("name", "unnamed")[:400]
            case = db.scalar(select(TestCase).where(
                TestCase.suite_id == suite.id, TestCase.class_name == cls, TestCase.name == tname))
            if not case:
                case = TestCase(suite_id=suite.id, class_name=cls, name=tname)
                db.add(case)
                db.flush()
            status, msg = "passed", None
            for tag, value in (("failure", "failed"), ("error", "error"), ("skipped", "skipped")):
                child = tc.find(tag)
                if child is not None:
                    status, msg = value, (child.get("message") or child.text or "")[:4000]
                    break
            try:
                duration = float(tc.get("time") or 0)
            except ValueError:
                duration = 0.0
            db.add(TestExecution(case_id=case.id, run_label=label, status=status, message=msg,
                                 duration_seconds=duration, executed_at=when))
            count += 1
    if not count:
        db.rollback()
        raise ValueError("No test cases found")
    db.commit()
    return {"executions": count}
