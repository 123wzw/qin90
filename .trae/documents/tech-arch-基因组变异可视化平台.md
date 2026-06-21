## 1. 架构设计

```mermaid
graph TD
    subgraph "Frontend Layer"
        F1["React 18 + TypeScript"]
        F2["D3.js (SVG 渲染层)"]
        F3["Deck.gl (WebGL 渲染层)"]
        F4["Zustand (状态管理)"]
        F5["React Router"]
    end

    subgraph "API Gateway Layer"
        A1["FastAPI + Uvicorn"]
        A2["RESTful API"]
        A3["WebSocket (实时进度)"]
    end

    subgraph "Service Layer"
        S1["vcf-parser (VCF解析服务)"]
        S2["query-engine (查询引擎)"]
        S3["analysis-service (关联分析)"]
    end

    subgraph "Data Layer"
        D1["ClickHouse (列式数据库)"]
        D2["PostgreSQL (元数据)"]
        D3["Redis (缓存)"]
        D4["MinIO (文件存储)"]
    end

    F1 --> A1
    A1 --> S1
    A1 --> S2
    A1 --> S3
    S1 --> D1
    S1 --> D4
    S2 --> D1
    S2 --> D2
    S2 --> D3
    S3 --> D1
    S3 --> D2
```

## 2. 技术选型

### 2.1 前端技术栈
- **框架**：React 18 + TypeScript 5.0
- **构建工具**：Vite 5.0
- **可视化库**：
  - D3.js v7 - 染色体条带图、坐标轴、SVG交互
  - Deck.gl v9 - WebGL高性能渲染百万级变异点
  - @luma.gl/core - WebGL底层封装
- **状态管理**：Zustand 4.0
- **路由**：React Router v6
- **样式**：TailwindCSS 3.0 + CSS Modules
- **UI组件**：Radix UI (无障碍基础组件)
- **图表库**：recharts (辅助图表)

### 2.2 后端技术栈
- **API框架**：FastAPI 0.109 + Python 3.11
- **ASGI服务器**：Uvicorn
- **VCF解析**：pysam + cyvcf2 (高性能C扩展)
- **生物信息分析**：
  - scikit-allel (LD分析)
  - scipy + statsmodels (统计检验)
  - pandas + numpy (数据处理)
- **数据库驱动**：
  - clickhouse-connect
  - asyncpg (PostgreSQL异步驱动)

### 2.3 数据存储
- **ClickHouse 24.3** - 列式存储，适合亿级变异数据的聚合查询
- **PostgreSQL 16** - 存储样本元数据、用户信息、分析任务
- **Redis 7.2** - 查询结果缓存、WebSocket会话管理
- **MinIO** - VCF原始文件存储

### 2.4 部署技术
- **容器化**：Docker + Docker Compose
- **进程管理**：Supervisor (多进程Python服务)
- **反向代理**：Nginx

## 3. 模块划分与目录结构

```
genome-viz-platform/
├── vcf-parser/                 # VCF解析入库模块
│   ├── src/
│   │   ├── parser.py          # VCF核心解析器
│   │   ├── annotator.py       # 变异注释引擎
│   │   ├── indexer.py         # 多维索引构建
│   │   └── clickhouse_writer.py # 批量写入器
│   ├── tests/
│   └── Dockerfile
├── query-engine/               # 查询引擎模块
│   ├── src/
│   │   ├── main.py            # FastAPI入口
│   │   ├── api/
│   │   │   ├── variants.py    # 变异查询API
│   │   │   ├── samples.py     # 样本管理API
│   │   │   └── tracks.py      # Track管理API
│   │   ├── services/
│   │   │   ├── variant_service.py
│   │   │   └── cache_service.py
│   │   └── db/
│   │       ├── clickhouse.py
│   │       └── postgres.py
│   ├── tests/
│   └── Dockerfile
├── visualization-frontend/     # 前端可视化模块
│   ├── src/
│   │   ├── components/
│   │   │   ├── GenomeBrowser/ # 基因组浏览器主组件
│   │   │   ├── Ideogram/      # 染色体条带图
│   │   │   ├── VariantTrack/  # 变异位点Track
│   │   │   ├── ComparisonView/ # 样本对比视图
│   │   │   └── AnalysisCharts/ # 分析图表组件
│   │   ├── layers/            # Deck.gl自定义渲染层
│   │   ├── stores/            # Zustand状态管理
│   │   ├── utils/             # 工具函数
│   │   └── App.tsx
│   ├── tests/
│   └── Dockerfile
├── analysis-service/           # 关联分析服务
│   ├── src/
│   │   ├── main.py
│   │   ├── ld_analysis.py     # 连锁不平衡分析
│   │   ├── pathway_enrichment.py # 通路富集分析
│   │   ├── phenotype_association.py # 表型关联分析
│   │   └── models/
│   ├── data/                  # 注释数据库(KEGG/Reactome)
│   ├── tests/
│   └── Dockerfile
└── docker-compose.yml
```

## 4. 路由定义

| 路由 | 页面/API | 说明 |
|------|----------|------|
| / | 首页 | 项目概览、快速入口 |
| /data | 数据管理页 | VCF文件列表、上传入口 |
| /browser | 基因组浏览器 | 主可视化界面 |
| /browser/compare | 样本对比 | 双样本镜像视图 |
| /analysis/ld | LD分析页 | 连锁不平衡热图 |
| /analysis/pathway | 通路富集页 | 气泡图展示 |
| /analysis/phenotype | 表型关联页 | 曼哈顿图展示 |
| /api/v1/variants/query | API | 区域变异查询 |
| /api/v1/vcf/upload | API | VCF文件上传 |
| /api/v1/analysis/ld | API | LD分析任务提交 |

## 5. API 定义

### 5.1 TypeScript 类型定义

```typescript
// 变异位点基础类型
interface Variant {
  id: string;
  chromosome: string;
  position: number;
  ref: string;
  alt: string;
  variantType: 'SNP' | 'INDEL' | 'SV';
  consequence: 'synonymous' | 'missense' | 'nonsense' | 'splice';
  gene: string;
  af: number; // 等位基因频率
  quality: number;
  filter: string;
  annotations: VariantAnnotation;
}

interface VariantAnnotation {
  hgvsc?: string;
  hgvsp?: string;
  clinvar?: string;
  gnomadAF?: number;
}

// 查询请求
interface VariantQueryRequest {
  sampleId: string;
  chromosome: string;
  start: number;
  end: number;
  filters?: {
    variantTypes?: string[];
    consequences?: string[];
    minAf?: number;
    genes?: string[];
  };
  limit?: number;
}

// LD分析请求
interface LDAnalysisRequest {
  sampleId: string;
  variantIds: string[];
  windowSize?: number;
  ldMeasure: 'r2' | 'd';
}

// LD分析响应
interface LDAnalysisResponse {
  taskId: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  matrix: number[][];
  variantIds: string[];
  positions: number[];
}

// 通路富集响应
interface PathwayEnrichmentResponse {
  pathways: PathwayResult[];
}

interface PathwayResult {
  id: string;
  name: string;
  database: 'KEGG' | 'Reactome';
  geneCount: number;
  geneRatio: number;
  bgRatio: number;
  pValue: number;
  adjustedPValue: number;
  enrichmentFactor: number;
  genes: string[];
}
```

## 6. 数据模型

### 6.1 ER图

```mermaid
erDiagram
    SAMPLE ||--o{ VARIANT : contains
    SAMPLE ||--o{ ANALYSIS_TASK : has
    VARIANT ||--o{ VARIANT_ANNOTATION : has
    GENE ||--o{ VARIANT : located_in
    PATHWAY ||--o{ GENE : includes
    USER ||--o{ SAMPLE : owns

    SAMPLE {
        uuid id PK
        string name
        string species
        string assembly
        string file_path
        int variant_count
        datetime created_at
        uuid user_id FK
    }

    VARIANT {
        string id PK
        string chromosome
        int position
        string ref
        string alt
        string variant_type
        string consequence
        string gene_id FK
        float af
        float quality
        string filter
        uuid sample_id FK
    }

    VARIANT_ANNOTATION {
        uuid id PK
        string variant_id FK
        string hgvsc
        string hgvsp
        string clinvar_sig
        float gnomad_af
    }

    GENE {
        string id PK
        string symbol
        string name
        string chromosome
        int start
        int end
        string strand
    }

    PATHWAY {
        string id PK
        string name
        string database
        string url
    }

    ANALYSIS_TASK {
        uuid id PK
        string type
        string status
        json parameters
        json result
        datetime created_at
        uuid sample_id FK
    }

    USER {
        uuid id PK
        string email
        string password_hash
        string role
    }
```

### 6.2 ClickHouse 表结构 (DDL)

```sql
-- 变异主表 (MergeTree引擎，按染色体+日期分区)
CREATE TABLE variants (
    sample_id UUID,
    chromosome LowCardinality(String),
    position Int32,
    ref String,
    alt String,
    variant_type LowCardinality(String),
    consequence LowCardinality(String),
    gene_id LowCardinality(String),
    af Float32,
    quality Float32,
    filter String,
    info Nested(
        key String,
        value String
    ),
    created_at DateTime DEFAULT now()
) ENGINE = MergeTree()
PARTITION BY (chromosome, toYYYYMM(created_at))
ORDER BY (sample_id, chromosome, position, gene_id)
SETTINGS index_granularity = 8192;

-- 基因维度表
CREATE TABLE genes (
    gene_id String,
    symbol String,
    name String,
    chromosome String,
    start Int32,
    end Int32,
    strand String
) ENGINE = ReplacingMergeTree()
ORDER BY gene_id;

-- 变异注释表
CREATE TABLE variant_annotations (
    variant_id String,
    hgvsc String,
    hgvsp String,
    clinvar_sig String,
    gnomad_af Float32,
    sift Float32,
    polyphen Float32
) ENGINE = MergeTree()
ORDER BY variant_id;

-- 跳数索引 (加速区域查询)
CREATE INDEX idx_variant_position ON variants (position) 
TYPE minmax GRANULARITY 4;

CREATE INDEX idx_variant_type ON variants (variant_type) 
TYPE set(0) GRANULARITY 1;

CREATE INDEX idx_consequence ON variants (consequence) 
TYPE set(0) GRANULARITY 1;

CREATE INDEX idx_gene_id ON variants (gene_id) 
TYPE bloom_filter(0.01) GRANULARITY 4;
```

### 6.3 PostgreSQL 表结构

```sql
-- 用户表
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(50) DEFAULT 'user',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 样本元数据表
CREATE TABLE samples (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    name VARCHAR(255) NOT NULL,
    species VARCHAR(100) DEFAULT 'Homo sapiens',
    assembly VARCHAR(50) DEFAULT 'hg38',
    file_path VARCHAR(1024),
    variant_count INTEGER DEFAULT 0,
    status VARCHAR(50) DEFAULT 'uploading',
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_samples_user ON samples(user_id);

-- 分析任务表
CREATE TABLE analysis_tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sample_id UUID REFERENCES samples(id),
    type VARCHAR(100) NOT NULL,
    status VARCHAR(50) DEFAULT 'pending',
    parameters JSONB,
    result JSONB,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);

CREATE INDEX idx_tasks_sample ON analysis_tasks(sample_id);
CREATE INDEX idx_tasks_status ON analysis_tasks(status);
```

## 7. 关键技术方案

### 7.1 高性能渲染方案
- **双渲染层架构**：
  - SVG层 (D3.js)：染色体条带图、坐标轴、hover tooltip、选择框等交互元素
  - WebGL层 (Deck.gl)：百万级变异点渲染，使用ScatterplotLayer + 自定义shader
- **LOD策略**：
  - 全基因组视图：密度热力图（预计算）
  - 染色体视图：每像素采样1个点
  - 基因区域视图：全量渲染 + 聚类合并
  - 外显子视图：单碱基分辨率，显示序列

### 7.2 数据查询优化
- **ClickHouse 预聚合**：预计算各染色体、各基因的变异密度
- **Redis缓存**：热点区域查询结果缓存5分钟
- **流式查询**：大区域查询采用HTTP分块传输，前端渐进式渲染
- **空间索引**：基于染色体+位置的主键排序，区域查询可直接利用主键索引

### 7.3 样本对比实现
- **视图同步**：使用Zustand共享缩放/平移状态
- **变异连线**：先查询两样本共有变异，在中间层绘制贝塞尔曲线连接
- **差异高亮**：使用集合运算（ClickHouse的ANY LEFT JOIN）快速识别体细胞突变

### 7.4 性能预算
- 单页面加载体积：< 2MB (gzipped)
- WebGL绘制调用：每帧 < 5次
- 内存占用：渲染100万点 < 200MB
- API响应时间：95分位数 < 200ms
