"""Readable views derived from recorded outputs. No model calls or data changes."""
import html
import re
from evidence import resolve_evidence

STAGES = {
    'seller': ('Seller research', 'Researching seller'),
    'prospect': ('Prospect research', 'Researching prospect'),
    'opportunities': ('Opportunity finder', 'Matching evidence'),
    'auditor': ('Evidence auditor', 'Auditing source evidence'),
    'writer': ('Sales writer', 'Formulating draft'),
    'reviewer': ('Reviewer', 'Checking claims'),
}

# Architecture notes for explaining the demo; these describe code, not model claims.
STAGE_HELP = {
    'seller': 'Input: seller website snapshots and optional selling context.\n'
              'Tools: OpenRouter model via requests; Python JSON and source-ID validation.\n'
              'Purpose: identify documented products, capabilities and unknowns. Runs alongside prospect research.',
    'prospect': 'Input: prospect website snapshots.\n'
                'Tools: OpenRouter model via requests; Python JSON and source-ID validation.\n'
                'Purpose: identify published business signals and unknowns, without assuming buying needs. Runs alongside seller research.',
    'opportunities': 'Input: both research outputs and collected snapshots.\n'
                     'Tools: a separate OpenRouter call via requests; Python checks citations, match labels and the three-opportunity limit.\n'
                     'Purpose: connect seller capabilities to prospect signals and label unconfirmed needs as hypotheses.',
    'auditor': 'Input: research, opportunities and numbered exact source excerpts.\n'
               'Tools: a separate OpenRouter call via requests; evidence.quote_catalog and Python validation check excerpt IDs and exact source text.\n'
               'Purpose: flag unsupported claims before writing. Invalid output gets one correction attempt; repeated failure stops analysis.',
    'writer': 'Input: research, opportunities, source snapshots and evidence audit.\n'
              'Tools: a separate OpenRouter call via requests; Python checks citations, three questions and the 60–100 word email.\n'
              'Purpose: draft the meeting brief, discovery questions, pitch and outreach email. Nothing is sent.',
    'reviewer': 'Input: draft, research, opportunities, snapshots and evidence audit.\n'
                'Tools: a separate OpenRouter call via requests; Python validates JSON, citations and revised draft structure.\n'
                'Purpose: review factual claims, flag limitations and revise the draft. Review is not a guarantee of truth.',
}


def stage_help(role):
    return STAGES[role][0] + '\n\n' + STAGE_HELP[role] + (
        '\n\nShared evidence collection: requests fetches public pages; BeautifulSoup extracts readable text. '
        'The app checks robots.txt and public addresses before supplying snapshots to the agents. '
        'Agents do not browse independently.\n\nLive mode uses model calls; saved replay reads recorded outputs.'
    )


def short_text(text, words=38):
    """An explicitly extractive preview, preserving the original wording."""
    tokens = text.split()
    return ' '.join(tokens[:words]) + ('…' if len(tokens) > words else '')


def stage_summary(role, output):
    if role in ('seller', 'prospect'):
        return short_text(output['summary'])
    if role == 'opportunities':
        items = output['opportunities']
        if not items:
            return 'No useful match established from the collected evidence.'
        hypotheses = sum(item['status'] == 'hypothesis to validate' for item in items)
        return short_text(f"{len(items)} potential matches; {hypotheses} hypotheses to validate. " + '; '.join(item['title'] for item in items))
    if role == 'auditor':
        flagged = sum(c['verdict'] != 'supported' for c in output['checks'])
        return f"{len(output['checks'])} claims audited; {flagged} require correction or qualification. Exact source quotes are available below."
    if role == 'writer':
        return short_text(output['meeting_brief'])
    checks = output['checks']
    flagged = sum(not check['supported'] for check in checks)
    return f"{len(checks)} claims reviewed; {flagged} flagged; {len(output['warnings'])} reviewer warnings. Revised draft available. Review is not a guarantee of truth."


def citations(ids):
    return ' '.join('[' + item + ']' for item in ids)


def draft_sections(draft):
    return [('Meeting brief', [draft['meeting_brief']]),
            ('Discovery questions', draft['discovery_questions']),
            ('30-second pitch', [draft['pitch']]),
            ('Email subject', [draft['email_subject']]),
            ('Email draft', [draft['email_body']]),
            ('Evidence', [citations(draft['source_ids']) or 'No sources cited.'])]


def stage_sections(role, output, sources=()):
    if role in ('seller', 'prospect'):
        field = 'capabilities' if role == 'seller' else 'business_signals'
        return [('Company', [output['company']]), ('Research summary', [output['summary']]),
                ('Documented capabilities' if role == 'seller' else 'Business signals',
                 [item['claim'] + ' ' + citations(item['source_ids']) for item in output[field]]),
                ('Unknowns', output['unknowns'] or ['No unknowns listed by this agent.'])]
    if role == 'opportunities':
        sections = []
        for item in output['opportunities']:
            sections.append((item['title'], [item['status'], 'Seller: ' + item['seller_capability'],
                            'Prospect: ' + item['prospect_signal'], item['rationale'], citations(item['source_ids'])]))
        return sections or [('Conclusion', ['No useful match established from the collected evidence.'])]
    if role == 'auditor':
        return [(c['verdict'].capitalize() + ': ' + c['claim'], [c['reason']] + [resolve_evidence(e, sources) + ' [' + e['source_id'] + ']' for e in c['evidence']]) for c in output['checks']] + [('Warnings', output['warnings'])]
    if role == 'writer':
        return draft_sections(output)
    checks = [('Flagged: ' if not c['supported'] else 'Supported by cited source: ') + c['claim'] + '\n' + c['reason'] + ' ' + citations(c['source_ids']) for c in output['checks']]
    return [('Claim checks', checks), ('Reviewer warnings', output['warnings'] or ['No reviewer warnings listed.'])] + [
        ('Revised ' + title.lower(), paragraphs) for title, paragraphs in draft_sections(output['revised_report'])]


def rich_text(text, source_ids=()):
    safe = html.escape(text).replace('\n', '<br>')
    return re.sub(r'\[([SP]\d+)\]', lambda m: '<a href="source:' + m[1] + '">[' + m[1] + ']</a>' if m[1] in source_ids else m[0], safe)


def sections_html(sections, source_ids=()):
    return '<style>a{color:#8eafff}p{line-height:145%}h3{font-size:14px;color:#aebbd1}</style>' + ''.join(
        '<h3>' + rich_text(title) + '</h3>' + ''.join('<p>' + rich_text(p, source_ids) + '</p>' for p in paragraphs)
        for title, paragraphs in sections)
