"""Gossip Report Generator - Turn EMR Contradictions into Gossip Stories.

This module transforms detected EMR contradictions into humanized gossip narratives,
making medical anomalies more engaging and memorable.
"""

import random
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional


class GossipTone(str, Enum):
    """Gossip tone levels."""
    LIGHT = "light"       # Playful, conversational八卦
    SERIOUS = "serious"  # Formal analysis but with personality
    HEAVY = "heavy"      # Maximum gossip drama


# Gossip templates for different contradiction types
GOSSIP_TEMPLATES_LIGHT = {
    "temporal": [
        "听说了吗？{patient_id} 的病历简直离谱——{description}",
        "哎呀呀，{patient_id} 的看病记录可有意思了，{description}",
        "我跟你们说个新鲜的，{patient_id} 的事可神了，{description}",
    ],
    "medication_duration": [
        "爆料！{patient_id} 出院后还在用住院药，{description}",
        "这事太逗了，{patient_id} 都出院了还在按住院的方案吃药，{description}",
        "笑死我了，{patient_id} 这波操作我也是服了，{description}",
    ],
    "repeated_diagnosis": [
        "绝了！{patient_id} 同一天既有'{positive_diagnosis}'又有'{negative_diagnosis}'，{description}",
        "你们猜怎么着，{patient_id} 居然在同一天被诊断出两个完全相反的结果，{description}",
    ],
    "department_conflict": [
        "OMG！{patient_id} 居然在同一时间同时出现在 '{department_1}' 和 '{department_2}'！",
        "我跟你说，{patient_id} 这个时间管理大师，{time_difference_minutes:.0f}分钟内跑了两个科室！",
    ],
}

GOSSIP_TEMPLATES_SERIOUS = {
    "temporal": [
        "【时间线异常】{patient_id}：{description}",
        "【时序问题】{patient_id} 的就诊记录存在时间矛盾，{description}",
    ],
    "medication_duration": [
        "【用药异常】{patient_id}：{description}",
        "【用药周期问题】{patient_id} 的用药记录显示异常，{description}",
    ],
    "repeated_diagnosis": [
        "【诊断矛盾】{patient_id}：同日出现矛盾诊断——{positive_diagnosis} 与 {negative_diagnosis}",
        "【诊断冲突】{patient_id} 的诊断记录存在逻辑冲突，{description}",
    ],
    "department_conflict": [
        "【科室冲突】{patient_id}：{time_difference_minutes:.0f}分钟内同时在 {department_1} 和 {department_2}",
        "【就诊地点异常】{patient_id} 存在科室重叠问题，{description}",
    ],
}

GOSSIP_TEMPLATES_HEAVY = {
    "temporal": [
        "🔥 惊天大瓜！{patient_id} 的病历造假实锤了——{description}！这事要是被查出来，够喝一壶的！",
        "⚠️ 重磅消息！{patient_id} 的就诊时间线根本经不起推敲，{description}！这不是失误，这是事故！",
    ],
    "medication_duration": [
        "💊 劲爆！{patient_id} 吃了{medication}整整{days_after_discharge}天——出院带药当住院药使？这波操作真是让人目瞪口呆！",
        "😱 离谱！{patient_id} 的用药记录简直是教科书级别的医疗事故，{description}！",
    ],
    "repeated_diagnosis": [
        "🤯 绝了绝了！{patient_id} 同一天诊断出'{positive_diagnosis}'又诊断出'{negative_diagnosis}'——这是哪门子的医学奇迹？",
        "😤 我都气笑了！{patient_id} 的诊断记录简直是在侮辱医学常识，{description}！",
    ],
    "department_conflict": [
        "🚀 {patient_id} 是怎么做到的？{time_difference_minutes:.0f}分钟从{department_1}瞬移到{department_2}——这不是看病，这是在拍科幻片！",
        "🎭 {patient_id} 的科室记录简直是bug一样的存在，{description}！建议医院IT部门好好查查！",
    ],
}

# Conversation format templates
CONVERSATION_TEMPLATES = [
    "👤 听说了吗？\n   {gossip}\n\n💬 真的吗？太离谱了！\n   {details}\n\n{reaction}",
    "🤫 悄悄跟你说个事...\n   {gossip}\n\n😮 天哪！这是什么神仙操作？\n   {details}\n\n{reaction}",
    "📢 特大新闻！\n   {gossip}\n\n🤔 这...这怎么解释？\n   {details}\n\n{reaction}",
]

CONVERSATION_REACTIONS = [
    "这医院也太不专业了吧！",
    "建议赶紧去查查，别被坑了！",
    "啧啧啧，这病历是谁写的？",
    "这事要是被患者知道还不得闹翻天？",
    "可怕...还是换个医院吧",
    "还好发现得早，不然麻烦大了",
    "得亏有人认真看病历！",
    "这系统得好好查查了！",
]


class GossipReportGenerator:
    """Generate gossip-style reports from EMR contradictions.

    Transforms dry medical contradictions into engaging narratives that
    make anomalies memorable and easier to investigate.
    """

    def __init__(self, tone: GossipTone = GossipTone.LIGHT):
        """Initialize the gossip report generator.

        Args:
            tone: Gossip tone level (light/serious/heavy)
        """
        self.tone = tone
        self._templates = self._get_templates()

    def _get_templates(self) -> Dict[str, List[str]]:
        """Get templates based on current tone."""
        if self.tone == GossipTone.LIGHT:
            return GOSSIP_TEMPLATES_LIGHT
        elif self.tone == GossipTone.HEAVY:
            return GOSSIP_TEMPLATES_HEAVY
        else:
            return GOSSIP_TEMPLATES_SERIOUS

    def get_gossip_tone(self) -> GossipTone:
        """Get current gossip tone setting.

        Returns:
            Current GossipTone enum value
        """
        return self.tone

    def set_tone(self, tone: GossipTone) -> None:
        """Set gossip tone level.

        Args:
            tone: New gossip tone level
        """
        self.tone = tone
        self._templates = self._get_templates()

    def _fill_template(self, contradiction: Dict[str, Any]) -> str:
        """Fill a gossip template with contradiction data.

        Args:
            contradiction: Contradiction dictionary

        Returns:
            Filled template string
        """
        ctype = contradiction.get("type", "unknown")
        templates = self._templates.get(ctype, self._templates.get("temporal", []))

        if not templates:
            templates = ["【异常】{description}"]

        template = random.choice(templates)
        return template.format(**contradiction)

    def format_as_conversation(self, contradiction: Dict[str, Any]) -> str:
        """Format a contradiction as a gossip conversation.

        Args:
            contradiction: Contradiction dictionary

        Returns:
            Conversation-formatted string
        """
        gossip_text = self._fill_template(contradiction)
        details = self._extract_details(contradiction)
        reaction = random.choice(CONVERSATION_REACTIONS)

        template = random.choice(CONVERSATION_TEMPLATES)
        return template.format(
            gossip=gossip_text,
            details=details,
            reaction=reaction,
        )

    def _extract_details(self, contradiction: Dict[str, Any]) -> str:
        """Extract details from contradiction for conversation format.

        Args:
            contradiction: Contradiction dictionary

        Returns:
            Details string
        """
        ctype = contradiction.get("type", "")

        if ctype == "temporal":
            return (
                f"时间：{contradiction.get('medication_time', '?')} vs "
                f"{contradiction.get('diagnosis_time', '?')}，"
                f"相差 {contradiction.get('days_before', '?')} 天"
            )
        elif ctype == "medication_duration":
            return (
                f"药物：{contradiction.get('medication', '?')}，"
                f"时间：{contradiction.get('medication_time', '?')}，"
                f"出院后 {contradiction.get('days_after_discharge', '?')} 天仍在使用"
            )
        elif ctype == "repeated_diagnosis":
            return (
                f"日期：{contradiction.get('date', '?')}，"
                f"记录ID：{', '.join(str(r) for r in contradiction.get('record_ids', []))}"
            )
        elif ctype == "department_conflict":
            return (
                f"科室1：{contradiction.get('department_1', '?')} @ {contradiction.get('time_1', '?')}，"
                f"科室2：{contradiction.get('department_2', '?')} @ {contradiction.get('time_2', '?')}，"
                f"时间差：{contradiction.get('time_difference_minutes', '?'):.0f} 分钟"
            )

        return contradiction.get("description", "无详细信息")

    def generate_patient_gossip(
        self,
        patient_id: str,
        contradictions: Dict[str, List[Dict[str, Any]]],
    ) -> Dict[str, Any]:
        """Generate a gossip report for a single patient.

        Args:
            patient_id: Patient identifier
            contradictions: Dictionary of contradiction lists by type

        Returns:
            Patient gossip report dictionary
        """
        all_contradictions = []
        for contr_list in contradictions.values():
            all_contradictions.extend(contr_list)

        if not all_contradictions:
            return {
                "patient_id": patient_id,
                "gossip": f"{patient_id} 的病历清清白白，没有任何矛盾！",
                "total_contradictions": 0,
                "contradiction_types": {},
                "conversations": [],
                "timestamp": datetime.now().isoformat(),
            }

        # Count by type
        type_counts = {k: len(v) for k, v in contradictions.items()}

        # Generate conversations for each contradiction
        conversations = []
        for contr in all_contradictions:
            conversations.append(self.format_as_conversation(contr))

        # Generate summary gossip
        total = len(all_contradictions)
        critical_count = sum(
            1 for c in all_contradictions if c.get("severity") == "critical"
        )
        warning_count = sum(
            1 for c in all_contradictions if c.get("severity") == "warning"
        )

        if total == 1:
            summary = f"哎，跟你们说，{patient_id} 的病历只有一个小问题，但这个问题可不简单——{all_contradictions[0].get('description', '')}"
        elif critical_count > 0:
            summary = f"大事不好！{patient_id} 的病历被我们发现了 {critical_count} 个严重问题！还有其他 {warning_count} 个需要注意的地方！这件事要是传出去，够院里喝一壶的！"
        elif warning_count > 0:
            summary = f"我跟你们说个事，{patient_id} 的病历有点意思——发现了 {warning_count} 个需要关注的问题。这事说大不大，说小不小，你们自己掂量掂量。"
        else:
            summary = f"好消息好消息！{patient_id} 的病历虽然有 {total} 个小问题，但都是信息级别的，不用太紧张。"

        return {
            "patient_id": patient_id,
            "gossip": summary,
            "total_contradictions": total,
            "critical_count": critical_count,
            "warning_count": warning_count,
            "contradiction_types": type_counts,
            "conversations": conversations,
            "contradictions": all_contradictions,
            "timestamp": datetime.now().isoformat(),
        }

    def generate_department_gossip(
        self,
        department: str,
        contradictions: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Generate a gossip report for cross-department contradictions.

        Args:
            department: Department name
            contradictions: List of department conflict contradictions

        Returns:
            Department gossip report dictionary
        """
        if not contradictions:
            return {
                "department": department,
                "gossip": f"{department} 科的病历暂时没有跨科室矛盾值得八卦！",
                "total_contradictions": 0,
                "patients": [],
                "timestamp": datetime.now().isoformat(),
            }

        patients = list(set(c.get("patient_id", "Unknown") for c in contradictions))
        patient_gossips = []

        for contr in contradictions:
            patient_id = contr.get("patient_id", "Unknown")
            time_diff = contr.get("time_difference_minutes", 0)

            if self.tone == GossipTone.LIGHT:
                gossip = f"{patient_id} 这个时间管理大师，{time_diff:.0f}分钟内跑了 {contr.get('department_1', '')} 和 {contr.get('department_2', '')} 两个科室！"
            elif self.tone == GossipTone.HEAVY:
                gossip = f"🚀 {patient_id} 是怎么做到的？{time_diff:.0f}分钟从{contr.get('department_1', '')}瞬移到{contr.get('department_2', '')}！这不是看病，这是在拍科幻片！"
            else:
                gossip = f"【科室重叠】{patient_id} 在 {time_diff:.0f} 分钟内同时在 {contr.get('department_1', '')} 和 {contr.get('department_2', '')}"

            patient_gossips.append({
                "patient_id": patient_id,
                "gossip": gossip,
                "details": self._extract_details(contr),
            })

        if self.tone == GossipTone.HEAVY:
            summary = f"🔥 惊天大瓜！{department} 科爆出 {len(patients)} 个患者的跨科室矛盾！这事要是在院里传开，那可就热闹了！"
        elif self.tone == GossipTone.LIGHT:
            summary = f"诶，你们知道吗？{department} 科最近有点意思，有 {len(patients)} 个患者的就诊记录存在跨科室问题。这事说大不大，但确实值得留意一下。"
        else:
            summary = f"【跨科室问题汇总】{department} 科共发现 {len(patients)} 个患者存在科室重叠记录，建议核查就诊时间真实性。"

        return {
            "department": department,
            "gossip": summary,
            "total_contradictions": len(contradictions),
            "affected_patients": len(patients),
            "patients": patient_gossips,
            "timestamp": datetime.now().isoformat(),
        }

    def generate_global_gossip(self, all_contradictions: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
        """Generate a global gossip report summarizing all contradictions.

        Args:
            all_contradictions: Dictionary mapping patient_ids to their contradictions

        Returns:
            Global gossip report dictionary
        """
        total_patients = len(all_contradictions)
        total_contradictions = sum(len(v) for v in all_contradictions.values())

        if total_contradictions == 0:
            return {
                "gossip": "🎉 太棒了！所有病历都没有发现矛盾！这家医院的病历质量堪称完美！",
                "total_patients": 0,
                "total_contradictions": 0,
                "by_severity": {},
                "by_type": {},
                "top_patients": [],
                "top_departments": [],
                "timestamp": datetime.now().isoformat(),
            }

        # Aggregate by severity
        severity_counts = {"critical": 0, "warning": 0, "info": 0}
        type_counts = {}
        department_counts = {}
        patient_scores = []

        for patient_id, contradictions in all_contradictions.items():
            patient_score = 0
            for contr in contradictions:
                sev = contr.get("severity", "info")
                ctype = contr.get("type", "unknown")

                if sev == "critical":
                    severity_counts["critical"] += 1
                    patient_score += 10
                elif sev == "warning":
                    severity_counts["warning"] += 1
                    patient_score += 5
                else:
                    severity_counts["info"] += 1
                    patient_score += 1

                type_counts[ctype] = type_counts.get(ctype, 0) + 1

                # Track departments
                dept1 = contr.get("department_1", "")
                dept2 = contr.get("department_2", "")
                if dept1:
                    department_counts[dept1] = department_counts.get(dept1, 0) + 1
                if dept2:
                    department_counts[dept2] = department_counts.get(dept2, 0) + 1

            if patient_score > 0:
                patient_scores.append((patient_id, patient_score))

        # Get top problematic patients
        top_patients = sorted(patient_scores, key=lambda x: -x[1])[:5]

        # Get top departments
        top_departments = sorted(
            department_counts.items(), key=lambda x: -x[1]
        )[:5]

        # Generate the gossip summary
        if severity_counts["critical"] > 0:
            if self.tone == GossipTone.HEAVY:
                summary = f"""🚨 紧急爆料！🚨

这家医院的病历系统简直是灾难现场！
- 影响患者：{total_patients} 人
- 严重矛盾：{severity_counts['critical']} 个（需要立即处理！）
- 警告级别：{severity_counts['warning']} 个
- 信息级别：{severity_counts['info']} 个

最严重的患者包括：{', '.join(p[0] for p in top_patients[:3])}

这事要是传出去，院长都得睡不着觉！"""
            elif self.tone == GossipTone.LIGHT:
                summary = f"""哎呀呀，今天这病历审完我可真是开了眼了...

一共看了 {total_patients} 个患者的病历，发现了不少问题：
- 严重问题（得赶紧处理）：{severity_counts['critical']} 个
- 需要留意的：{severity_counts['warning']} 个
- 小问题：{severity_counts['info']} 个

问题最多的患者是：{', '.join(p[0] for p in top_patients[:3])}

你们说这医院是不是得好好整顿一下了？"""
            else:
                summary = f"""【全局病历矛盾报告】

检查范围：{total_patients} 名患者
矛盾总数：{total_contradictions} 条

按严重程度分布：
- 严重（Critical）：{severity_counts['critical']} 条
- 警告（Warning）：{severity_counts['warning']} 条
- 信息（Info）：{severity_counts['info']} 条

按类型分布：
{chr(10).join(f"  - {k}: {v} 条" for k, v in type_counts.items())}

高风险患者：
{chr(10).join(f"  - {p[0]}: 评分 {p[1]}" for p in top_patients)}

涉及科室：
{chr(10).join(f"  - {d[0]}: {d[1]} 条矛盾" for d in top_departments)}"""
        else:
            summary = f"""好消息！经过全面检查，{total_patients} 名患者的病历中只发现了 {total_contradictions} 个问题，而且都不严重。

按类型分布：{', '.join(f'{k}({v})' for k, v in type_counts.items())}

继续保持！"""

        return {
            "gossip": summary,
            "total_patients": total_patients,
            "total_contradictions": total_contradictions,
            "by_severity": severity_counts,
            "by_type": type_counts,
            "top_patients": [{"patient_id": p[0], "score": p[1]} for p in top_patients],
            "top_departments": [{"department": d[0], "count": d[1]} for d in top_departments],
            "timestamp": datetime.now().isoformat(),
        }
