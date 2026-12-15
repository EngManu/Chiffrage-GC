# -*- coding: utf-8 -*-
"""Les parcours navigateur ne sont pas collectés par pytest : ils ont besoin de
Playwright et se lancent à la main (`make verifier-ui`)."""

collect_ignore = ["test_plan_metre_ui.py", "test_plan_metre_pdf.py", "test_liaison.py"]
