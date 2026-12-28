"""Call locally from an existing server. Returns a preview, never sends it."""
from continuity import nearest,request

def preview(question,model,rules,approved_pairs,recent=(),sources=()):
    # Pass only pre-screened pairs belonging to the current account.
    matches=[i for s,i in nearest(question,approved_pairs)[:3] if s>=.12]
    body=request(question,model,rules,[approved_pairs[i][:2] for i in matches])
    import json
    data=json.loads(body['input'])
    data.update(recent_dialogue=list(recent)[-6:],verified_source_excerpts=list(sources))
    body['input']=json.dumps(data,ensure_ascii=False)
    return body,matches
