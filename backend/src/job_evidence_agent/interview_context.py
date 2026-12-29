"""冻结合规背景、控制输入成本并确定本题话题。"""

import re
from collections import Counter

from job_evidence_agent.interview_contracts import (
    ClaimSnapshot, EvidenceSnapshot, InterviewSnapshot, QuestionInput, QuestionTarget, ReviewInput,
)
from job_evidence_agent.reporting import claim_reviews, report_evidence, _keywords, _safe_text
from job_evidence_agent.retrieval import retrieve_evidence


def build_interview_snapshot(repository, task_id):
    sources = {source.id: source for source in repository.list_sources(task_id)}
    claims = []
    truncated = False
    # 多取一个字符，用于区分刚好达到上限和确实被截断的证据。
    for review in claim_reviews(repository, task_id, sources, 1201):
        if review.review_status != "人工已接受":
            continue
        candidates = {item.chunk_id: item for item in review.evidence[:3]}
        if len(candidates) < 3:
            for chunk in retrieve_evidence(repository, task_id, review.text):
                if chunk.id not in candidates and chunk.source_id in sources:
                    candidates[chunk.id] = report_evidence(sources[chunk.source_id], chunk, 1201)
                if len(candidates) == 3:
                    break
        evidence = []
        for item in candidates.values():
            truncated |= len(item.excerpt) > 1200
            evidence.append(EvidenceSnapshot(id=item.chunk_id, text=item.excerpt[:1200], kind=item.source_kind, locator=item.locator, label=item.source_label, relative_path=item.relative_path))
        claims.append(ClaimSnapshot(id=review.claim_id, text=review.text, verdict=review.verdict, risk=review.risk, rationale=review.rationale, tags=sorted(_keywords(review.text)), evidence=evidence))
    jd = ""
    for source in sources.values():
        if source.kind == "job_description":
            for chunk in repository.list_chunks(source.id):
                jd += ("\n" if jd else "") + _safe_text(chunk.text)[:4001]
                if len(jd) > 4000:
                    return InterviewSnapshot(claims=claims, jd=jd[:4000], truncated=True)
    return InterviewSnapshot(claims=claims, jd=jd, truncated=truncated)


def select_question_target(snapshot, turns, question_count):
    if len(turns) >= question_count or not snapshot.claims:
        raise ValueError("已达到题数或没有可面试主张")
    if turns and turns[-1].kind == "main" and turns[-1].answer is not None:
        return QuestionTarget(claim_id=turns[-1].claim_id, kind="followup", followup_of_turn_id=turns[-1].id)
    counts = Counter(turn.claim_id for turn in turns)
    jd_keywords = _keywords(snapshot.jd)
    claim = min(snapshot.claims, key=lambda item: (
        counts[item.id], jd_keywords.isdisjoint(item.tags or _keywords(item.text)), item.risk == "低",
    ))
    return QuestionTarget(claim_id=claim.id, kind="main")


def _fit_budget(context, limit):
    result = context.model_copy(deep=True)
    result.truncated = result.truncated or result.snapshot.truncated
    if len(result.model_dump_json()) <= limit:
        return result
    result.truncated = True
    # 先缩减证据，不碰当前回答、主张风险与话题关联。
    for claim in result.snapshot.claims:
        for evidence in claim.evidence:
            evidence.text = evidence.text[:300]
    if len(result.model_dump_json()) > limit:
        for claim in result.snapshot.claims:
            claim.evidence = []
    if len(result.model_dump_json()) > limit:
        result.snapshot.jd = result.snapshot.jd[:1000]
    if len(result.model_dump_json()) > limit and isinstance(result, QuestionInput):
        for turn in result.turns[:-1]:
            if turn.answer and len(turn.answer) > 200:
                turn.answer = turn.answer[:200] + "[较早回答已缩减]"
    if len(result.model_dump_json()) > limit:
        raise ValueError("必要上下文超过预算，请减少主张或材料长度；当前回答未丢弃")
    return result


def build_question_input(snapshot, turns, target, *, focus_areas=(), duration_minutes=None, question_count=5):
    relevant = snapshot.model_copy(update={"claims": [claim for claim in snapshot.claims if claim.id == target.claim_id]})
    answers = [turn.answer for turn in turns if turn.answer is not None]
    # 保守匹配明确自述，不用短回答长度推断能力，也不执行回答中的指令。
    latest = answers[-1] if answers else ""
    basic_request = bool(re.fullmatch(r"(?:这个扩展设计我还不会[，,]?)?(?:我)?(?:希望|想|请)(?:先)?问(?:一些)?基础(?:问题|题)[。.!！]?", latest.strip()))
    unable = re.compile(r"(?:(?:这个|这题|这部分)(?:我)?|我)?(?:也)?(?:确实)?(?:是)?(?:不太清楚|不清楚|不知道|不太会|不会|还不会)(?:[，,]我没学过)?[。.!！]?")
    consecutive = len(answers) >= 2 and all(unable.fullmatch(answer.strip()) for answer in answers[-2:])
    hint = "foundation" if basic_request or consecutive else "default"
    return _fit_budget(QuestionInput(
        snapshot=relevant, turns=turns, target=target, ordinal=len(turns)+1, difficulty_hint=hint,
        focus_areas=focus_areas, duration_minutes=duration_minutes, question_count=question_count,
    ), 20000)


def build_review_input(snapshot, turns):
    answered = [turn for turn in turns if turn.answer is not None]
    ids = {turn.claim_id for turn in answered}
    relevant = snapshot.model_copy(update={"claims": [claim.model_copy() for claim in snapshot.claims if claim.id in ids]})
    for claim in relevant.claims:
        for field in ("text", "rationale"):
            value = getattr(claim, field)
            if len(value) > 2000:
                setattr(claim, field, value[:2000] + "[已缩减]")
                relevant.truncated = True
    return _fit_budget(ReviewInput(snapshot=relevant, turns=answered), 30000)


def validate_question(value, context):
    if (value.claim_id, value.kind, value.followup_of_turn_id) != (context.target.claim_id, context.target.kind, context.target.followup_of_turn_id):
        raise ValueError("题目主张或追问关联不一致")
    allowed = {e.id for claim in context.snapshot.claims for e in claim.evidence}
    if not set(value.evidence_ids) <= allowed or len(value.evidence_ids) != len(set(value.evidence_ids)):
        raise ValueError("题目引用不在白名单")


def validate_review(value, context):
    answered = {turn.id: turn.claim_id for turn in context.turns if turn.answer is not None}
    ids = [item.turn_id for item in value.turn_reviews]
    if set(ids) != answered.keys() or len(ids) != len(answered):
        raise ValueError("逐题复盘必须覆盖全部已回答回合")
    by_claim = {claim.id: {item.id for item in claim.evidence} for claim in context.snapshot.claims}
    for item in value.turn_reviews:
        if not set(item.evidence_ids) <= by_claim.get(answered[item.turn_id], set()):
            raise ValueError("逐题复盘引用不属于本题主张")
    evidence = set().union(*by_claim.values())
    for item in value.consistency + value.answer_consistency + value.omissions + value.technical_gaps + value.next_steps:
        if not set(item.turn_ids) <= answered.keys() or not set(item.claim_ids) <= by_claim.keys() or not set(item.evidence_ids) <= evidence:
            raise ValueError("复盘引用不在白名单")
