# EMR Gossip Network (病历八卦网络)

构建患者-病历关系图，AI 自动发现同一患者跨时间、跨科室多份病历中的诊断/用药/检查矛盾，如同社交网络中的八卦传播。用 LLM 生成「八卦报告」，让矛盾自己浮出水面。

## 项目简介

本项目解决医院病历数据中的矛盾发现问题。当同一患者在不同时间、不同科室就诊时，医生很难发现病历之间的潜在矛盾。本工具通过构建病历关系图，结合规则检测和 LLM 语义分析，自动发现这些「八卦」并生成可读报告。

### 核心功能

- **病历关系图构建**：将患者、诊断、药物、检查构建为关系网络
- **时间矛盾检测**：发现药物在诊断之前、手术在入院之前等时间矛盾
- **药物矛盾检测**：发现药物禁忌组合、剂量累积、过敏冲突等
- **跨科室矛盾检测**：发现同一时间在两个不同科室就诊的矛盾
- **LLM 语义分析**：利用大语言模型发现文本语义层面的矛盾
- **八卦报告生成**：拟人化、八卦风格报告输出

### 技术栈

- **Python**：数据处理、图构建、LLM 调用
- **TypeScript/Node.js**：CLI 界面
- **NetworkX**：图数据结构和算法
- **OpenAI / Anthropic Claude**：LLM 语义分析

## 安装

### 前置依赖

- Python 3.10+
- Node.js 18+
- npm 或 yarn

### 第一步：克隆项目

```bash
git clone <repository-url>
cd emr-gossip-network
```

### 第二步：安装 Python 依赖

```bash
# 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

### 第三步：安装 Node.js CLI 依赖

```bash
cd cli
npm install
npm run build
cd ..
```

### 第四步：配置环境变量

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env 填入您的 API 密钥
# LLM_PROVIDER=openai
# OPENAI_API_KEY=your_openai_api_key_here
```

### 第五步：验证安装

```bash
# 验证 Python 模块
python -c "from src.data.loader import load_csv; print('OK')"

# 验证 CLI
./cli/dist/index.js --version
```

## 快速开始

### 步骤 1：准备 EMR 数据

将您的 EMR 数据放入 CSV 或 JSON 文件，必要字段：

| 字段 | 说明 | 示例 |
|------|------|------|
| patient_id | 患者唯一标识 | P001 |
| diagnosis | 诊断（ICD-10 或中文） | J18.9 肺炎 |
| medication | 药物名称和剂量 | 阿莫西林 500mg |
| timestamp | 就诊时间 | 2024-01-15 09:30 |
| department | 科室名称 | 心内科 |

> 示例数据参考 `data/sample_patients.csv`，可使用 `data/sample_config.yaml` 自定义检测规则。

### 步骤 2：运行矛盾分析

```bash
# 使用 Python CLI（控制台输出）
python -m src.main --input data/sample_patients.csv

# 生成 HTML 报告
python -m src.main --input data/sample_patients.csv --output report.html --format html

# 使用 TypeScript CLI
./cli/dist/index.js analyze data/sample_patients.csv --output report.json
```

### 步骤 3：选择输出格式

| 格式 | 适用场景 | 命令参数 |
|------|----------|----------|
| console | 快速查看、直接终端浏览 | `--format console` |
| json | 程序后续处理、数据导出 | `--format json` |
| markdown | 文档存档、Git 提交 | `--format markdown` |
| html | 精美报告、分享展示 | `--format html` |

### 步骤 4：解读八卦报告

生成的八卦报告将展示：

- **八卦源头**：哪些患者的病历存在矛盾
- **矛盾类型**：时间矛盾、药物冲突、跨科室冲突
- **八卦详情**：具体的矛盾描述和来源病历
- **八卦关系图**：可视化展示患者-病历-矛盾关系
- **LLM 分析**（如启用）：语义层面的深度矛盾解读

### 步骤 5：导出关系图（可选）

```bash
# 导出 GEXF 格式（可用 Gephi 打开）
python -m src.main --input data/sample_patients.csv --export-gexf graph.gexf

# 或使用 TypeScript CLI
./cli/dist/index.js graph --export graph.gexf --input data/sample_patients.csv
```

## 命令行参数详解

### Python CLI

```bash
python -m src.main [选项]
```

| 参数 | 必选 | 说明 | 示例 |
|------|------|------|------|
| `--input INPUT` | 是 | 输入数据路径（文件、目录或数据库连接字符串） | `--input data/patients.csv` |
| `--output OUTPUT` | 否 | 输出报告路径（默认输出到控制台） | `--output report.html` |
| `--format FORMAT` | 否 | 输出格式：`json`/`markdown`/`html`/`console`（默认 console） | `--format html` |
| `--llm LLM` | 否 | LLM 提供商：`openai`/`anthropic`/`local`/`none`（默认 openai） | `--llm anthropic` |
| `--gossip-tone TONE` | 否 | 八卦语气：`light`/`medium`/`heavy`/`serious`（默认 medium） | `--gossip-tone heavy` |
| `--config CONFIG` | 否 | 配置文件路径（默认 `data/sample_config.yaml`） | `--config myconfig.yaml` |
| `--export-gexf PATH` | 否 | 导出 GEXF 格式关系图路径 | `--export-gexf output.gexf` |
| `--verbose` | 否 | 显示详细日志（含 DEBUG 信息） | `--verbose` |
| `--no-progress` | 否 | 隐藏进度条 | `--no-progress` |

**高级参数：**

```bash
# 批量分析整个目录
python -m src.main --input data/ --output batch_report/

# 指定 LLM 模型
python -m src.main --input data/sample.csv --llm openai --openai-model gpt-4-turbo

# 关闭 LLM，仅使用规则检测（离线模式）
python -m src.main --input data/sample.csv --llm none
```

### TypeScript CLI

```bash
./cli/dist/index.js <命令> [选项]
```

**命令：**

| 命令 | 说明 |
|------|------|
| `analyze <input>` | 分析 EMR 数据文件 |
| `report [options]` | 生成八卦报告 |
| `graph [options]` | 导出关系图 |
| `version` | 显示版本号 |
| `help [command]` | 显示帮助信息 |

**全局选项：**

| 选项 | 说明 | 示例 |
|------|------|------|
| `-o, --output <path>` | 输出文件路径 | `-o report.html` |
| `-f, --format <type>` | 输出格式 | `--format json` |
| `-t, --tone <tone>` | 八卦语气 | `--tone heavy` |
| `-v, --verbose` | 详细输出 | `-v` |

**使用示例：**

```bash
# 分析数据
./cli/dist/index.js analyze data/sample_patients.csv -o result.json -f json

# 生成 HTML 报告
./cli/dist/index.js report --input data/sample.csv -o report.html -f html --tone light

# 导出关系图
./cli/dist/index.js graph --input data/sample.csv --export graph.gexf

# 管道输入
cat data/sample.csv | ./cli/dist/index.js analyze
```

## 报告输出示例

### HTML 报告

生成的 HTML 报告包含以下区域：

1. **八卦概览卡片**：显示检测到的矛盾总数、各类型分布
2. **八卦关系图**：D3.js 交互式关系网络，展示患者-诊断-药物连接
3. **矛盾时间线**：可折叠的时间线视图，按患者分组
4. **详细八卦列表**：
   - 矛盾类型标签（时间/药物/科室/语义）
   - 严重程度（critical/warning/info）
   - 涉及病历摘要
   - LLM 分析结论（如启用）
5. **八卦氛围指示器**：展示整体数据质量评分

### JSON 输出示例

```json
{
  "summary": {
    "total_contradictions": 3,
    "critical": 1,
    "warning": 1,
    "info": 1
  },
  "contradictions": [
    {
      "id": "CTR-001",
      "type": "temporal",
      "severity": "critical",
      "patient_id": "P003",
      "description": "药物「胰岛素」在诊断「低血糖」之前 3 天已开具",
      "involved_records": ["R001", "R002"]
    }
  ]
}
```

## 配置文件说明

系统支持两种配置方式：

### 方式一：YAML 配置文件

复制 `data/sample_config.yaml` 作为模板：

```yaml
# 启用/禁用各类检测
detection:
  temporal:
    enabled: true
    medication_before_diagnosis_days: 7
  department_conflict:
    enabled: true
    max_departments_per_day: 2
  medication:
    enabled: true
    check_drug_interactions: true

# 八卦语气
gossip:
  tone: "medium"  # light / medium / heavy / serious

# LLM 配置
llm:
  provider: "openai"
  model: "gpt-4"
```

### 方式二：.env 环境变量

```bash
LLM_PROVIDER=openai
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-4
LOG_LEVEL=INFO
DEFAULT_GOSSIP_TONE=medium
DEFAULT_OUTPUT_FORMAT=console
```

### 配置优先级

环境变量 > 命令行参数 > YAML 配置文件 > 默认值

## 常见问题 FAQ

**Q: 提示 "No module named 'src'" 怎么解决？**

```bash
# 确保在项目根目录运行
cd emr-gossip-network
python -m src.main --input data/sample_patients.csv

# 或将项目根目录加入 PYTHONPATH
export PYTHONPATH="${PWD}:${PYTHONPATH}"
```

**Q: LLM API 调用失败怎么解决？**

1. 检查 `.env` 中的 API 密钥是否正确
2. 确认网络可以访问 OpenAI/Anthropic API
3. 使用 `--llm none` 关闭 LLM，仅使用规则检测
4. 或配置 `--llm local` 使用本地模型（如 Ollama）

**Q: 如何处理大量数据（>10万条记录）？**

```bash
# 使用批量模式和配置文件优化
python -m src.main --input big_data/ --config data/sample_config.yaml --verbose

# 或分批处理
python -m src.main --input data/batch1.csv --output report1.json
python -m src.main --input data/batch2.csv --output report2.json
```

**Q: 如何只检测特定类型的矛盾？**

编辑 `data/sample_config.yaml`，禁用不需要的检测模块：

```yaml
detection:
  temporal:
    enabled: true
  medication:
    enabled: false  # 禁用药物检测
  department_conflict:
    enabled: false  # 禁用科室冲突检测
  semantic:
    enabled: false  # 禁用 LLM 语义检测
```

**Q: HTML 报告中的八卦关系图无法显示？**

确保在 Web 服务器上打开报告（避免 file:// 协议下的跨域限制）：

```bash
# Python 内置服务器
cd output
python -m http.server 8000
# 访问 http://localhost:8000/report.html
```

**Q: 如何在 CI/CD 环境中使用？**

```bash
# 设置离线模式（无需 API 密钥）
python -m src.main --input data/sample.csv --llm none --output result.json --format json

# 验证退出码
echo $?  # 0 表示成功
```

## 项目结构

```
emr-gossip-network/
├── src/                    # Python 源码
│   ├── data/               # 数据加载和解析
│   ├── graph/              # 关系图构建
│   ├── detection/          # 矛盾检测规则
│   ├── reports/            # 报告生成
│   ├── llm/                # LLM 调用封装
│   └── main.py             # 主程序入口
├── cli/                    # TypeScript CLI
│   └── src/
├── templates/              # HTML 模板
├── data/                   # 示例数据
└── tests/                  # 单元测试
```

## 开发

```bash
# 运行 Python 测试
pytest tests/

# 运行 TypeScript 测试
cd cli && npm test

# 代码检查
ruff check src/
```

## 许可证

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
