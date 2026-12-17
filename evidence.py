"""Stable exact excerpts for model selection, also reconstructed during replay."""


def quote_catalog(sources):
    result = {}
    for source in sources:
        lines = [line[:200] for line in source['text'].splitlines() if len(line) >= 20][:20]
        for index, text in enumerate(lines, 1):
            result[source['id']+'Q'+str(index)] = {'source_id': source['id'], 'quote': text}
    return result


def resolve_evidence(item, sources):
    return quote_catalog(sources).get(item.get('quote_id'), {}).get('quote', item.get('quote', ''))
