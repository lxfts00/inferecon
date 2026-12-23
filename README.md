<!-- Keep these links. Translations will automatically update with the README. -->
[Deutsch](https://zdoc.app/de/lxfts00/inferecon) | 
[English](https://zdoc.app/en/lxfts00/inferecon) | 
[Español](https://zdoc.app/es/lxfts00/inferecon) | 
[Français](https://zdoc.app/fr/lxfts00/inferecon) | 
[日本語](https://zdoc.app/ja/lxfts00/inferecon) | 
[한국어](https://zdoc.app/ko/lxfts00/inferecon) | 
[Português](https://zdoc.app/pt/lxfts00/inferecon) | 
[Русский](https://zdoc.app/ru/lxfts00/inferecon)
# Inferecon

推断型信息搜集工具 — 从非结构化情报到结构化攻击目标清单。

## 核心概念

传统的资产侦察通过扫描和爆破发现"已知存在"的信息。**推断型搜集**则是第三维度：从已知技术栈出发，推断出隐藏的关联资产。

```
JD 文本 → LLM 结构化提取 → 规则引擎推断 → 可信度验证 → 攻击面清单
```

六种推断模式：存在性、缺失性、命名约定、基础设施归属、非结构化到结构化抽取、时序推断。

Inferecon 先实现最实用的两种：**LLM 结构化抽取** + **存在性规则推断**。

## 快速开始

```bash
cd Projects/inferecon
pip install -e ".[dev]"

# 配置 API Key — 编辑项目根目录的 .env 文件
# DEEPSEEK_API_KEY=sk-your-key-here
# ANTHROPIC_API_KEY=sk-ant-your-key-here
# KIMI_API_KEY=sk-your-key-here
# GLM_API_KEY=your-key-here

# 分析一篇 JD
inferecon scan --jd-file job.txt --company "Acme Corp" --model deepseek

# 或直接用 python -m（不需要配置 PATH）
python -m src.cli.main scan --jd-file job.txt --model deepseek-reasoner

# 查看可用的 LLM provider
inferecon providers

# JSON 输出
inferecon scan --jd-file job.txt --output json --output-file result.json

# 验证推断出的目标（DNS/TCP 探测）
inferecon verify
```

## 多模型支持

内置一个 Provider 抽象层，通过统一接口路由到不同 LLM：

| 别名 | 实际模型 | API |
|------|---------|-----|
| `claude` | Claude Sonnet 4.5 | Anthropic 原生 |
| `claude-haiku` | Claude Haiku 4.5 | Anthropic 原生 |
| `kimi` | Moonshot v1 128k | OpenAI 兼容 |
| `deepseek` | DeepSeek Chat | OpenAI 兼容 |
| `deepseek-reasoner` | DeepSeek Reasoner | OpenAI 兼容 |
| `glm` | GLM-4 Plus | OpenAI 兼容 |
| `glm-4-flash` | GLM-4 Flash | OpenAI 兼容 |

也支持 provider 前缀语法，如 `deepseek/deepseek-chat`、`anthropic/claude-opus-4-8`。

## API Key 配置

三种方式，优先级从高到低：

1. **环境变量** — `$env:DEEPSEEK_API_KEY = "sk-..."`
2. **项目 .env 文件** — 编辑项目根目录的 `.env`（推荐）
3. **用户级 .env 文件** — `~/.inferecon.env`（跨项目共享）

```env
# 项目根目录 .env
DEEPSEEK_API_KEY=sk-your-deepseek-key-here
ANTHROPIC_API_KEY=sk-ant-your-key-here
KIMI_API_KEY=sk-your-key-here
GLM_API_KEY=your-key-here
```

`.gitignore` 已配置忽略 `.env` 和 `*.db`，密钥不会被提交。

## 输出版面示例

```
╭────────────────╮
│ Inferecon Scan │
│ 目标: AcmeCorp │
╰────────────────╯

📋 提取结果（Acme Corp / Senior Backend Engineer）

  技术栈 (8):
    🟢 Docker        0.95  存在性推断: Docker Compose → Docker
    🟢 Kubernetes     1.00  从JD提取
    🟢 Kafka          0.95  从JD提取
    ...

  推断 (5):
    🟡 etcd           0.95  K8s 默认使用 etcd 作为后端存储
    🟡 Kafka:9092     0.81  Kafka 默认监听 9092 端口
    ...

════════════════════════════════════════════
✅ 提取 8 项 | 💡 推断 5 项 | 🔤 1234 tokens
════════════════════════════════════════════
```

## 项目结构

```
inferecon/
├── src/
│   ├── cli/
│   │   ├── main.py          # Click CLI 入口（scan / providers / verify）
│   │   └── output.py         # Rich 终端输出格式化
│   ├── extractors/
│   │   ├── base.py           # 提取器基类
│   │   └── jd_extractor.py   # 招聘 JD 提取器
│   ├── llm/
│   │   ├── client.py         # 多 Provider 统一接口（Anthropic + OpenAI 兼容）
│   │   ├── prompts.py        # 提示词模板
│   │   └── structured_output.py  # Pydantic 输出校验
│   ├── models/
│   │   ├── base.py           # SQLAlchemy Base
│   │   ├── entity.py         # 技术实体（technology/service/subdomain...）
│   │   ├── relationship.py   # 实体关系
│   │   ├── extraction.py     # 提取记录
│   │   └── inference_record.py   # 推断审计记录（Phase 2）
│   ├── store/
│   │   ├── database.py       # 异步 SQLite 连接管理
│   │   └── entity_store.py   # 实体 CRUD 操作
│   ├── inference/
│   │   └── existential.py    # 存在性推断引擎
│   └── verify/
│       └── verifier.py       # 推断验证器（DNS / TCP 探测）
├── config/
│   ├── default.yaml          # 默认配置（LLM fallback chain / 推断参数）
│   ├── prompts/
│   │   └── jd_extraction.yaml
│   └── rules/
│       ├── existential_rules.yaml  # 存在性推断规则（容器/数据库/CI/消息队列等）
│       └── web_apps.yaml           # Web 应用推断规则（网关/Swagger/认证等）
├── tests/
│   ├── test_llm/test_client.py           # LLM 路由和解析测试
│   ├── test_extractors/test_jd_extractor.py
│   └── test_inference/test_existential.py  # 推断引擎测试
├── pyproject.toml
├── .env.example              # （查看 .env 示例）
└── .gitignore
```

## Phase 2 功能

### 跨源可信度增强

相同技术出现在多个 JD 中时，自动提升置信度（默认 ×1.2，上限 0.98）。

### 推断审计追踪

每次推断记录到 `inference_records` 表中，包含完整链式关系：
- 推断类型（existential / cross_source_boost）
- 来源实体 → 目标实体
- 基础置信度 → 最终置信度
- 推理逻辑
- 验证状态（pending / verified / refuted）

### 模块化规则包

规则以 YAML 文件存放在 `config/rules/` 目录，自动加载所有 `*.yaml` 文件。
添加新规则只需创建新的 YAML 文件，无需修改代码。

```yaml
# 规则格式示例
rules:
  - if_entity: {type: "technology", name: "Kubernetes"}
    then_entity: {type: "technology", name: "etcd"}
    confidence: 0.95
    logic: "K8s 默认使用 etcd 作为后端存储"
    additional:
      - {type: "service", name: "kube-apiserver:6443"}
```

### 推断验证 (inferecon verify)

从数据库中读取未验证的推断，通过 DNS 解析和 TCP 连接验证目标是否真实存在。

```bash
inferecon verify              # 验证所有 pending 推断
inferecon verify --timeout 10 # 自定义超时
```

## CLI 命令参考

```
inferecon scan      扫描目标（从 JD 提取 + 推断）
  --jd TEXT          粘贴 JD 文本
  --jd-file PATH     从文件读取 JD
  --company TEXT     公司名称
  --job-title TEXT   岗位名称
  --model TEXT       LLM 模型 (claude / kimi / deepseek / glm)
  --provider TEXT    强制指定 provider
  --output TEXT      输出格式 (rich / json)
  --output-file PATH JSON 输出文件路径
  --db-path PATH     数据库文件路径
  --no-infer         跳过推断阶段
  --verbose          详细日志

inferecon providers  列出可用的 LLM provider 和状态

inferecon verify     验证推断目标
  --db-path PATH     数据库文件路径
  --timeout FLOAT    验证超时（秒）
  --output TEXT      输出格式 (rich / json)
```

## 测试

```bash
pytest                              # 运行全部测试（41 tests）
ruff check src/ tests/              # 代码质量检查
```
