"""Assigns a sub-category to a skill or agent, within the category its name already gave it.

Each category that divides clearly lists its sub-categories in order: the first one with a keyword
among the words of the name wins, so narrower topics come before broader ones. A name without any
of the keywords goes to `general`. Categories left out of `SUBCATEGORIES` (too small, or without
clear divisions) have no sub-categories at all.
"""

from dataclasses import dataclass

from app.services.categories import tokenize

GENERAL = "general"
_GENERAL_NAME = "General"


@dataclass(frozen=True)
class Subcategory:
    # Unique within its category only.
    slug: str
    name: str
    keywords: frozenset[str]


def _sub(slug: str, name: str, keywords: str) -> Subcategory:
    return Subcategory(slug, name, frozenset(keywords.split()))


SUBCATEGORIES: dict[str, tuple[Subcategory, ...]] = {
    "agent-workflows": (
        _sub(
            "skill-building",
            "Skill building",
            "skill skills",
        ),
        _sub(
            "memory-context",
            "Memory & context",
            "context context7 memory session handoff handover compact compaction "
            "checkpoint resume distiller distill curator mempalace",
        ),
        _sub(
            "spec-driven-development",
            "Spec-driven development",
            "sdd sddpro speckit openspec bmad bmod gsd spec",
        ),
        _sub(
            "orchestration",
            "Orchestration",
            "orchestrator orchestration orchestrate coordinator multi subagent swarm "
            "dispatcher delegate delegation parallel team pipeline tasker conductor "
            "manager",
        ),
        _sub(
            "autonomous-loops",
            "Autonomous loops",
            "loop loops autonomous autopilot ralph continuous iterative harness self",
        ),
        _sub(
            "claude-mcp-tools",
            "Claude, MCP & tools",
            "claude mcp hook hooks command slash copilot codex cursor antigravity rules",
        ),
    ),
    "testing": (
        _sub(
            "end-to-end-browser",
            "End-to-end & browser",
            "e2e playwright cypress browser selenium smoke screen responsive web",
        ),
        _sub(
            "unit-tests-tdd",
            "Unit tests & TDD",
            "unit tdd jest vitest pytest mock mocking fixture mutation bdd cucumber gherkin",
        ),
        _sub(
            "regression-coverage",
            "Regression & coverage",
            "regression coverage flaky baseline snapshot syrupy retest",
        ),
        _sub(
            "qa",
            "QA",
            "qa qe uat quality validation gate protocol verifier validator",
        ),
    ),
    "product-management": (
        _sub(
            "planning",
            "Planning",
            "plan plans planner planning roadmap taskplanner sprint scrum estimate "
            "estimation milestone",
        ),
        _sub(
            "requirements-specs",
            "Requirements & specs",
            "spec specs requirements requirement prd specification clarify clarifier "
            "elicitor brief interview interviews grill",
        ),
        _sub(
            "issues-tickets",
            "Issues & tickets",
            "issue issues ticket tickets jira linear triage backlog epic story",
        ),
        _sub(
            "ideas",
            "Ideas",
            "idea ideas brainstorm brainstorming ideate ideation decision matrix",
        ),
        _sub(
            "retrospectives",
            "Retrospectives",
            "retro retrospective standup",
        ),
        _sub(
            "product-strategy",
            "Product strategy",
            "product pm po",
        ),
    ),
    "infrastructure": (
        _sub(
            "release-deploy",
            "Release & deploy",
            "release releasing deploy deployer deployment ship shipper shipping rollout "
            "rollback canary uploader",
        ),
        _sub(
            "containers",
            "Containers",
            "docker dockerfile container kubernetes k8s helm",
        ),
        _sub(
            "ci-cd",
            "CI/CD",
            "ci cd pipeline devops dependabot",
        ),
        _sub(
            "networking",
            "Networking",
            "network networking dns cname bgp ipsec nat ipv4 ipv6 vpn sdwan meraki "
            "switching f5 globalprotect palo routing ssl tls netdiag https redirect "
            "nginx cisco",
        ),
        _sub(
            "cloud",
            "Cloud",
            "aws azure gcp cloud cloudflare cloudfront vercel netlify digitalocean s3 "
            "serverless lambda terraform iac pulumi storage wrangler",
        ),
        _sub(
            "monitoring-reliability",
            "Monitoring & reliability",
            "sre monitoring observability prometheus grafana telemetry logging logger "
            "alerting reliability resilience chaos uptime healthcheck health",
        ),
    ),
    "design": (
        _sub(
            "accessibility",
            "Accessibility",
            "accessibility a11y wcag aria accesslint contrast alt",
        ),
        _sub(
            "design-systems",
            "Design systems",
            "system systems token tokens typography tipografia color colour palette "
            "theme spacing scale consistency guide",
        ),
        _sub(
            "motion-3d",
            "Motion & 3D",
            "animation animator motion interaction interactions microinteraction "
            "microinteractions transition transizioni threejs animejs lottie",
        ),
        _sub(
            "icons-graphics",
            "Icons & graphics",
            "icon icons svg logo graphic illustration illustrations illustrazioni art "
            "canva image favicon chart visual",
        ),
        _sub(
            "ui-ux",
            "UI & UX",
            "ui ux uiux uxd interface interfaces wireframe mockup prototype layout "
            "figma responsive",
        ),
    ),
    "business": (
        _sub(
            "trading",
            "Trading",
            "trading trader stock option options polymarket zerodha upstox fyers dhan "
            "angelone shark broker futures",
        ),
        _sub(
            "legal-compliance",
            "Legal & compliance",
            "legal lawyer advogado contract contracts compliance regulatory policy "
            "disclaimer governance terms cookie",
        ),
        _sub(
            "finance-billing",
            "Finance & billing",
            "finance financial accounting budget billing invoice payment payments "
            "payroll pricing revenue ledger tax cost cash stripe paytm expenditure",
        ),
        _sub(
            "leadership-strategy",
            "Leadership & strategy",
            "ceo cfo coo cto cio cco cko vp chief executive startup founder director "
            "strategy consultant",
        ),
        _sub(
            "sales-support",
            "Sales & support",
            "sales crm customer support helpdesk closer proposal leads cpq",
        ),
        _sub(
            "operations-hr",
            "Operations & HR",
            "hr hiring recruiter talent employee procurement operations logistics "
            "inventory order cargo production dealer wholesale marketplace",
        ),
    ),
    "marketing": (
        _sub(
            "seo",
            "SEO",
            "seo serp keyword sitemap robots canonical hreflang gsc links linking geo "
            "aeo backlink eeat rich noindex disavow cannibalization url schema entity",
        ),
        _sub(
            "ads-analytics",
            "Ads & analytics",
            "ad ads advertising campaign ga4 gtag utm conversion conversions cro funnel "
            "audiences audience sponsored",
        ),
        _sub(
            "social-community",
            "Social & community",
            "social instagram tiktok linkedin twitter reddit youtube community influencer",
        ),
        _sub(
            "brand-strategy",
            "Brand & strategy",
            "brand branding positioning competitor competitive market cmo awareness "
            "marketing strategist trend growth",
        ),
    ),
    "data": (
        _sub(
            "databases-sql",
            "Databases & SQL",
            "database db dba sql nosql postgres postgresql mysql sqlite mongodb prisma "
            "supabase schema migration query index indexing drizzle d1 clickhouse",
        ),
        _sub(
            "analytics-charts",
            "Analytics & charts",
            "analytics analyst analysis statistics stats viz chart dashboard bi data "
            "science pandas numpy jupyter stata forecast amplitude",
        ),
        _sub(
            "pipelines-scraping",
            "Pipelines & scraping",
            "etl elt dbt scraper scraping crawl crawler apify ingest parser export json "
            "csv xml table",
        ),
    ),
    "writing": (
        _sub(
            "articles-content",
            "Articles & content",
            "article blog content post author newsletter faq headline heading section",
        ),
        _sub(
            "editing-proofreading",
            "Editing & proofreading",
            "editor editing proofread proofreader humanizer humanize tone grammar "
            "readability rewrite reviewer lexical style",
        ),
        _sub(
            "storytelling-scripts",
            "Storytelling & scripts",
            "story storyteller storytelling narrative narrator script scriptwriter "
            "screenwriter lore hook book",
        ),
        _sub(
            "translation",
            "Translation",
            "translation translate translator i18n l10n localization localize",
        ),
        _sub(
            "copywriting",
            "Copywriting",
            "copy copywriter copywriting microcopy",
        ),
        _sub(
            "summaries",
            "Summaries",
            "summary summarizer summarize recap stenographer scribe",
        ),
    ),
    "security": (
        _sub(
            "audits-reviews",
            "Audits & reviews",
            "audit auditor review reviewer scanner scan verifier gatekeeper",
        ),
        _sub(
            "identity-access",
            "Identity & access",
            "auth authentication authorization oauth jwt permission identity iam "
            "entitlement entitlements secret",
        ),
        _sub(
            "threats-pentesting",
            "Threats & pentesting",
            "threat pentest attack attacker exploit recon reversing red malware ioc "
            "frida sigma stride dread injection fuzzing",
        ),
        _sub(
            "privacy-safety",
            "Privacy & safety",
            "privacy gdpr ccpa dpo safety contentsafety guardrails",
        ),
    ),
    "frontend": (
        _sub(
            "react-nextjs",
            "React & Next.js",
            "react nextjs next jsx tsx redux shadcn tanstack remix mui",
        ),
        _sub(
            "vue-angular-others",
            "Vue, Angular & others",
            "vue nuxt angular svelte astro lit solidjs htmx",
        ),
        _sub(
            "wordpress-blocks",
            "WordPress & blocks",
            "wordpress wp block blocks fse shopify",
        ),
        _sub(
            "html-css-pages",
            "HTML, CSS & pages",
            "html html5 css tailwind markup favicon manifest landing hero footer "
            "breadcrumb navigation section page website site",
        ),
    ),
    "documentation": (
        _sub(
            "api-docs",
            "API docs",
            "api openapi",
        ),
        _sub(
            "guides-onboarding",
            "Guides & onboarding",
            "guide onboarding onboard walkthrough tutorial manual user explain explainer hire",
        ),
        _sub(
            "wikis-knowledge",
            "Wikis & knowledge",
            "wiki knowledge glossary confluence readme",
        ),
        _sub(
            "diagrams-papers",
            "Diagrams & papers",
            "mermaid diagram diagrams latex overleaf quarto",
        ),
    ),
    "backend": (
        _sub(
            "api-design",
            "API design",
            "api endpoint route rest graphql openapi",
        ),
        _sub(
            "laravel-php",
            "Laravel & PHP",
            "laravel php symfony octane frankenphp eloquent socialite",
        ),
        _sub(
            "python-django",
            "Python & Django",
            "django fastapi flask",
        ),
        _sub(
            "java-dotnet-node",
            "Java, .NET & Node",
            "spring springboot jpa dotnet node nestjs express bun hono",
        ),
        _sub(
            "messaging-realtime",
            "Messaging & realtime",
            "websocket realtime queue broker message messaging redis event job",
        ),
    ),
    "research": (
        _sub(
            "citations-evidence",
            "Citations & evidence",
            "citation citations evidence bib fact source sources hypothesis validator",
        ),
        _sub(
            "market-trends",
            "Market & trends",
            "market trend customer audience competitor account talent",
        ),
        _sub(
            "web-deep-research",
            "Web & deep research",
            "web deep explore explorer scout google",
        ),
    ),
    "version-control": (
        _sub(
            "pull-requests",
            "Pull requests",
            "pr pull merge",
        ),
        _sub(
            "commits-changelogs",
            "Commits & changelogs",
            "commit commits committer changelog conventional",
        ),
        _sub(
            "github",
            "GitHub",
            "github gh",
        ),
        _sub(
            "git-branches",
            "Git & branches",
            "git branch branching worktree worktrees",
        ),
    ),
    "ai-engineering": (
        _sub(
            "evaluation",
            "Evaluation",
            "evaluation evaluator eval evals benchmark hallucination judge gate sycophancy",
        ),
        _sub(
            "prompts",
            "Prompts",
            "prompt prompts prompting",
        ),
        _sub(
            "rag-embeddings",
            "RAG & embeddings",
            "rag embedding embeddings chunking chunker retrieval retriever reranking semantic",
        ),
        _sub(
            "models-training",
            "Models & training",
            "ml learning pytorch tensorflow vision transformer gan openai gemini gpt "
            "inference nlp llm classifier",
        ),
    ),
    "debugging": (
        _sub(
            "errors-fixes",
            "Errors & fixes",
            "fixer error errors bug bugs fix resolver bugfix exception handling",
        ),
        _sub(
            "forensics-incidents",
            "Forensics & incidents",
            "forensics incident crash failure rca root",
        ),
    ),
    "code-quality": (
        _sub(
            "code-review",
            "Code review",
            "review reviewer pr critic",
        ),
        _sub(
            "refactoring",
            "Refactoring",
            "refactor refactoring refactorer debt modernizer moderniser modernization "
            "simplifier legacy bloat unused",
        ),
    ),
    "productivity": (
        _sub(
            "google-workspace",
            "Google Workspace",
            "gws google drive gmail",
        ),
        _sub(
            "pdfs-documents",
            "PDFs & documents",
            "pdf docx document slide slides ppt pptx presentation",
        ),
    ),
    "media": (
        _sub(
            "images",
            "Images",
            "image images faceswap screenshots",
        ),
        _sub(
            "video",
            "Video",
            "video remotion manim heygen ffmpeg avatar videodb ltx2",
        ),
        _sub(
            "3d-shaders",
            "3D & shaders",
            "threejs shaders shader 3d effect",
        ),
        _sub(
            "audio-speech",
            "Audio & speech",
            "audio music muzik speech sound elevenlabs transcriber daw",
        ),
    ),
    "programming-languages": (
        _sub(
            "python",
            "Python",
            "python py",
        ),
        _sub(
            "go-rust",
            "Go & Rust",
            "go golang rust",
        ),
        _sub(
            "java-cpp-csharp",
            "Java, C++ & C#",
            "java cpp csharp",
        ),
        _sub(
            "dependencies",
            "Dependencies",
            "dependency deps package",
        ),
    ),
}

_NAMES = {
    (category, subcategory.slug): subcategory.name
    for category, subcategories in SUBCATEGORIES.items()
    for subcategory in subcategories
}


def subcategorize(category: str, name: str) -> str | None:
    """The slug of the sub-category of `name`; `None` when `category` is not divided."""
    subcategories = SUBCATEGORIES.get(category)
    if subcategories is None:
        return None
    words = set(tokenize(name))
    # A plural counts like its singular.
    words |= {word.removesuffix("s") for word in words}
    for subcategory in subcategories:
        if words & subcategory.keywords:
            return subcategory.slug
    return GENERAL


def subcategory_display_name(category: str, slug: str) -> str:
    return _NAMES.get((category, slug), _GENERAL_NAME if slug == GENERAL else slug)
