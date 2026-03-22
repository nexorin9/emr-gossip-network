# EMR Gossip Network - 示例数据说明

本目录包含用于测试和演示的模拟 EMR（电子病历）数据集。

## 文件列表

| 文件 | 说明 |
|------|------|
| `sample_patients.csv` | 10 个模拟患者的病历记录，跨 3 个以上科室 |
| `sample_contradictions.csv` | 预设的矛盾案例，用于验证检测准确性 |
| `drug_interactions.json` | 药物相互作用知识库 |
| `sample_config.yaml` | 系统配置文件示例 |
| `README.md` | 本说明文件 |

## 数据格式

### sample_patients.csv

CSV 格式，包含以下字段：

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| patient_id | string | 是 | 患者唯一标识 |
| age | integer | 否 | 年龄 |
| gender | string | 否 | 性别（男/女） |
| department | string | 是 | 科室 |
| timestamp | datetime | 是 | 时间戳（YYYY-MM-DD HH:MM） |
| doctor | string | 否 | 医生姓名 |
| diagnosis | string | 是 | 诊断（ICD-10 编码或中文） |
| medication | string | 是 | 用药（药物名+剂量） |
| examination | string | 否 | 检查结果 |
| test_results | string | 否 | 检验结果 |
| allergy | string | 否 | 过敏史 |
| notes | string | 否 | 备注 |

### sample_contradictions.csv

预设矛盾案例 CSV 格式，包含以下字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| patient_id | string | 患者标识 |
| record1_timestamp | datetime | 第一条记录时间 |
| record1_department | string | 第一条记录科室 |
| record1_type | string | 第一条记录类型（diagnosis/medication/treatment/procedure） |
| record1_content | string | 第一条记录内容 |
| record2_timestamp | datetime | 第二条记录时间 |
| record2_department | string | 第二条记录科室 |
| record2_type | string | 第二条记录类型 |
| record2_content | string | 第二条记录内容 |
| contradiction_type | string | 矛盾类型 |
| severity | string | 严重等级（critical/high/warning/info） |
| description | string | 矛盾详细描述 |

### drug_interactions.json

JSON 格式药物相互作用知识库，包含：

- `interactions[]`：药物相互作用列表
- `allergy_conflicts[]`：过敏交叉反应
- `drug_category_interactions[]`：药物类别间相互作用

### sample_config.yaml

YAML 格式系统配置文件，配置项说明：

- `data_sources`：数据源路径和格式
- `detection`：各类矛盾检测规则开关和阈值
- `gossip`：八卦报告语气和内容配置
- `llm`：LLM 提供商和模型配置
- `output`：输出格式和目录配置
- `logging`：日志级别和输出配置

## 示例患者编号

- P001 ~ P010：对应 10 个模拟患者

## 包含的预设矛盾

1. **药物-诊断冲突**：已知过敏药物仍被开具
2. **时间矛盾**：手术/检查在入院之前
3. **科室冲突**：同一时间段在两个不同科室
4. **药物相互作用**：抗凝药与抗血小板药联用增加出血风险
5. **治疗连续性缺失**：科室间治疗方案不统一
6. **疾病进展漏诊**：CKD 分期延迟

## 使用方法

```bash
# 加载示例数据进行测试
python -m src.main --input data/sample_patients.csv --output output/report.md --format markdown

# 验证矛盾检测准确性
python -m src.main --input data/sample_patients.csv --verify data/sample_contradictions.csv
```

## 注意事项

- 所有数据均为**完全虚构**的模拟数据，请勿用于真实医疗决策
- 患者姓名、ID、诊断、用药均为随机生成
- 如有雷同纯属巧合