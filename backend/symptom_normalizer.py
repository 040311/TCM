# -*- coding: utf-8 -*-
"""Normalize clinical symptom phrases into stable graph nodes."""

from __future__ import annotations

import re
from typing import Iterable


SYMPTOM_MARKERS = [
    "月经",
    "经量",
    "经期",
    "经行",
    "周期",
    "闭经",
    "停经",
    "痛经",
    "腹痛",
    "腹胀",
    "下腹",
    "小腹",
    "少腹",
    "腰",
    "乳",
    "胸胁",
    "胸",
    "肛门",
    "坠胀",
    "血块",
    "出血",
    "流血",
    "带下",
    "白带",
    "外阴",
    "阴道",
    "瘙痒",
    "恶心",
    "呕吐",
    "头晕",
    "乏力",
    "疲倦",
    "神疲",
    "眠",
    "寐",
    "纳",
    "食欲",
    "便",
    "尿",
    "溲",
    "胎动",
    "不孕",
    "宫腔",
    "潮热",
    "盗汗",
    "口干",
    "口苦",
    "咽干",
    "心烦",
    "畏寒",
    "肢冷",
]

SYMPTOM_NORMALIZATION_RULES = [
    ("月经停闭", ["停经", "闭经", "未行经", "未来潮", "月经不来", "尚未行经", "初潮偏迟"]),
    ("月经周期延后", ["周期延后", "周期推迟", "月经后期", "月经推迟", "月经稀发", "2月1行", "两月一行"]),
    ("月经周期提前", ["周期提前", "月经提前", "经期提前"]),
    ("月经周期紊乱", ["周期不规律", "周期紊乱", "月经紊乱", "先后无定", "经行不规律", "月经不规律"]),
    ("行经时间延长", ["经期延长", "经期长", "淋漓不尽", "点滴不净", "经行淋漓", "绵绵不断", "终日淋漓"]),
    ("经期缩短", ["经期缩短", "经期短"]),
    ("经量减少", ["经量少", "经量偏少", "量少", "量偏少", "月经量少", "月经稀少", "经量减少", "月经量减少"]),
    ("经量增多", ["经量多", "量多", "月经量多", "经量增多", "量明显增多", "崩漏"]),
    ("经色异常", ["经色暗", "色暗", "暗红", "色偏暗", "色淡", "色鲜红", "色黯", "色紫黯", "经色偏暗", "经色淡", "色淡黯", "色黯红"]),
    ("经血有块", ["血块", "有血块", "夹血块", "血块多", "血块明显", "瘀块", "有块"]),
    ("经行腹痛", ["痛经", "经行腹痛", "经期腹痛", "行经腹痛", "冷痛", "得热痛减"]),
    ("阴道出血", ["阴道流血", "阴道少量流血", "阴道出血", "阴道少量出血", "少量流血", "少量出血", "异常出血", "再次出血", "流血", "出血"]),
    ("阴道褐色分泌物", ["褐色分泌物", "褐色分 泌物", "褐色白带", "褐色血性分泌物"]),
    ("带下异常", ["带下", "白带增多", "白带异常", "分泌物增多", "阴道分泌物", "脓性白带", "豆渣样", "色白", "淡黄", "色黄", "质稀薄", "臭秽", "泡沫状"]),
    ("外阴瘙痒不适", ["外阴瘙痒", "阴痒", "阴部干涩", "瘙痒"]),
    ("下腹疼痛", ["下腹痛", "小腹痛", "少腹痛", "腹痛", "下腹隐痛", "小腹隐痛", "少腹胀痛", "左下腹痛", "右下腹痛"]),
    ("下腹胀坠", ["腹胀", "下腹胀", "小腹胀", "坠胀", "肛门坠胀", "下腹坠", "小腹下坠", "少腹坠"]),
    ("腰酸腰痛", ["腰酸", "腰痛", "腰骶酸痛", "腰膝酸软", "腰酸如折", "腰部酸痛"]),
    ("乳房胀痛", ["乳胀", "乳房胀痛", "乳房胀", "经前乳胀", "乳痛", "乳房"]),
    ("胸胁胀满", ["胸胁", "胸胁满闷", "胸闷", "嗳气", "叹息"]),
    ("乏力疲倦", ["乏力", "疲倦", "神疲", "神疲肢倦", "神疲思睡", "倦怠", "体倦"]),
    ("头晕", ["头晕", "头昏", "眩晕", "头晕耳鸣", "头晕目眩"]),
    ("睡眠欠佳", ["睡眠差", "眠差", "眠欠佳", "睡眠欠佳", "失眠", "多梦", "早醒", "入睡困难", "少寐", "思睡"]),
    ("纳差", ["纳差", "食少", "食欲差", "胃纳差", "纳呆", "食欲不振", "纳少"]),
    ("恶心呕吐", ["恶心", "呕吐", "呕逆", "干呕"]),
    ("大便异常", ["便溏", "便秘", "大便稀", "大便干", "大便不调", "腹泻", "泄泻", "便结"]),
    ("小便异常", ["尿频", "尿急", "尿痛", "小便频", "夜尿", "夜尿多", "小便不利", "小便黄赤", "溲黄"]),
    ("妊娠腹痛下坠", ["胎动不安", "胎动下坠", "先兆流产", "保胎"]),
    ("求孕未孕", ["不孕", "备孕", "生育要求", "未孕", "求孕"]),
    ("宫腔形态异常线索", ["宫腔粘连", "宫腔内粘连", "子宫内粘连", "内膜薄", "子宫内膜薄"]),
    ("宫腔残留影像线索", ["宫腔残留", "妊娠残留", "残留物"]),
    ("潮热盗汗", ["潮热", "盗汗", "烘热", "汗出"]),
    ("口干口苦", ["口干", "口苦", "咽干", "口苦咽干", "口干咽燥"]),
    ("情志不舒", ["情绪", "烦躁", "易怒", "抑郁", "焦虑", "心烦"]),
    ("畏寒肢冷", ["畏寒", "肢冷", "畏寒肢冷", "小腹冷感"]),
    ("面色异常", ["面色萎黄", "面色晦黯", "面色苍白"]),
]

CANONICAL_SYMPTOMS = {canonical for canonical, _ in SYMPTOM_NORMALIZATION_RULES}
CANONICAL_SYMPTOMS.update({"月经异常", "阴道异常", "腹部不适", "腰部不适", "宫腔异常"})

NORMAL_SYMPTOM_PHRASES = {
    "纳可",
    "纳眠可",
    "纳眠佳",
    "眠可",
    "眠一般",
    "二便调",
    "二便可",
    "二便正常",
    "大小便正常",
    "小便正常",
    "大便正常",
    "白带正常",
    "阴道畅",
    "阴道通畅",
    "无臭气",
    "妊娠早期",
    "平素月经周期规律",
    "月经周期规律",
    "既往月经周期基本正常",
}

NOISE_PHRASES = [
    "患者否认",
    "否认",
    "无特殊",
    "生命体征平稳",
    "医师签名",
    "科室",
    "性别",
    "年龄",
    "服务号",
    "注：",
]


def normalize_symptoms_text(text: str, limit: int | None = None) -> str:
    symptoms: list[str] = []
    for token in split_symptom_text(text):
        symptoms.extend(normalize_symptom_terms(token))
    return "、".join(unique_terms(symptoms, limit=limit))


def normalize_symptom_terms(text: str) -> list[str]:
    term = clean_symptom(text)
    if not term or contains_noise(term):
        return []
    compact = compact_symptom(term)
    if is_normal_or_negated_symptom(term, compact):
        return []
    if term in CANONICAL_SYMPTOMS:
        return [term]

    matched = []
    comparable = compact.replace("+", "").replace("＋", "")
    for canonical, keywords in SYMPTOM_NORMALIZATION_RULES:
        if any(keyword in comparable for keyword in keywords):
            matched.append(canonical)

    if matched:
        return unique_terms(matched, limit=5)

    fallback = infer_broad_symptom(compact)
    return [fallback] if fallback else []


def split_symptom_text(text: str) -> list[str]:
    value = normalize_cell(text)
    if not value:
        return []
    parts = [value]
    parts.extend(re.split(r"[，,、；;\n\r]+", value))
    return [part for part in parts if normalize_cell(part)]


def clean_symptom(text: str) -> str:
    text = normalize_cell(text)
    text = re.sub(r"^[0-9.．、\-\s]+", "", text)
    text = re.sub(r"(近|患者|复诊|病史[:：]?)", "", text)
    text = text.strip(" ，,。；;：:")
    if len(text) > 72:
        return ""
    return text


def compact_symptom(text: str) -> str:
    text = normalize_cell(text)
    text = re.sub(r"(症见|现|自诉|诉|伴有|伴|患者|复诊|近来|近日|目前)", "", text)
    text = re.sub(r"[\s:：，,。；;、（）()]", "", text)
    return text.strip()


def is_normal_or_negated_symptom(term: str, compact: str) -> bool:
    if not compact:
        return True
    if compact in NORMAL_SYMPTOM_PHRASES:
        return True
    if "正常" in compact or "通畅" in compact:
        return True
    if "规律" in compact and not any(keyword in compact for keyword in ["不规律", "无规律", "欠规律"]):
        return True
    if re.search(r"(痛经|血块|腰酸|腰痛|乳胀|腹痛|出血|流血|瘙痒|白带|带下)[-－]$", term):
        return True
    if re.search(r"^(无|未见|否认)(痛经|血块|腰酸|腰痛|乳胀|腹痛|出血|流血|阴道流血|外阴瘙痒|白带|带下)", compact):
        return True
    if compact.startswith("无") and "无明显诱因" not in compact and any(
        marker in compact for marker in ["痛经", "血块", "乳胀", "腰酸", "腹痛", "流血", "出血", "白带", "带下"]
    ):
        return True
    if compact.endswith("可") and any(marker in compact for marker in ["纳", "眠", "二便"]):
        return True
    return False


def infer_broad_symptom(compact: str) -> str:
    if any(keyword in compact for keyword in ["月经", "经期", "经量", "周期", "经行"]):
        return "月经异常"
    if any(keyword in compact for keyword in ["阴道", "出血", "流血"]):
        return "阴道异常"
    if any(keyword in compact for keyword in ["下腹", "小腹", "少腹", "腹"]):
        return "腹部不适"
    if "腰" in compact:
        return "腰部不适"
    if any(keyword in compact for keyword in ["宫腔残留", "内膜薄", "宫腔粘连"]):
        return "宫腔异常"
    return ""


def contains_noise(text: str) -> bool:
    return any(noise in text for noise in NOISE_PHRASES)


def normalize_cell(value: object) -> str:
    text = str(value or "").strip()
    text = re.sub(r"\s+", " ", text)
    return text


def unique_terms(items: Iterable[str], limit: int | None = None) -> list[str]:
    seen = set()
    result = []
    for item in items:
        clean = normalize_cell(item)
        if not clean or clean in seen:
            continue
        seen.add(clean)
        result.append(clean)
        if limit and len(result) >= limit:
            break
    return result
