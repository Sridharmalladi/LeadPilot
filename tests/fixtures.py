"""Synthetic unit-test data only. Never used as demonstration reports."""
SOURCES = [
    {"id": "S1", "url": "https://seller.example.com/", "title": "Seller", "text": "Seller provides inventory software.", "fetched_at": "2026-12-16T12:00:00+00:00", "origin": "fetched"},
    {"id": "P1", "url": "https://buyer.example.com/", "title": "Buyer", "text": "Buyer operates retail stores.", "fetched_at": "2026-12-16T12:00:00+00:00", "origin": "fetched"},
]
DRAFT = {"meeting_brief": "Discuss inventory software with the retailer [S1] [P1].", "discovery_questions": ["How do you manage inventory?", "Which workflows matter?", "How do you evaluate tools?"], "pitch": "We provide inventory software [S1].", "email_subject": "Inventory discussion", "email_body": "Hello, we provide inventory software [S1]. I would like to learn about your retail workflows [P1]. Could we discuss how your team manages inventory across its stores? We could explore whether our software fits your priorities and what you would need to evaluate that fit. Would a short conversation next week be useful? We would welcome the chance to understand your evaluation process. Thank you for considering a conversation.", "source_ids": ["S1", "P1"]}
OUTPUTS = {
    "seller": {"company": "Seller", "summary": "Inventory software [S1].", "capabilities": [{"claim": "Inventory software", "source_ids": ["S1"]}], "unknowns": ["Integrations"]},
    "prospect": {"company": "Buyer", "summary": "Retail stores [P1].", "business_signals": [{"claim": "Operates stores", "source_ids": ["P1"]}], "unknowns": ["Current tools"]},
    "opportunities": {"opportunities": [{"title": "Inventory discussion", "seller_capability": "Inventory tools", "prospect_signal": "Retail stores", "rationale": "Ask about fit; needs are unknown.", "source_ids": ["S1", "P1"], "status": "hypothesis to validate"}]},
    "writer": DRAFT,
    "reviewer": {"checks": [{"claim": "Seller provides inventory software", "supported": True, "reason": "Documented on seller page", "source_ids": ["S1"]}], "revised_report": DRAFT, "warnings": []},
}

OUTPUTS['auditor'] = {'checks': [{'claim': 'Seller provides inventory software', 'verdict': 'supported', 'reason': 'Direct evidence', 'evidence': [{'source_id': 'S1', 'quote': 'Seller provides inventory software.'}]}], 'warnings': []}
