"""Assigns a category to a skill or agent from its name alone.

The taxonomy below was derived from the names already in the catalog. A name is split into
words (kebab-case, snake_case, camelCase and Title Case all work) and common words in Italian,
Spanish, Portuguese and Turkish are translated to English. Every category then scores the
keywords it finds among the words and the two-word phrases of the name: a topic keyword
("security", "kubernetes") weighs 2 and a generic one ("reviewer", "patterns") weighs 1.

The best score wins if it is at least 2 and no other category has as much, except that an
activity ("testing", "documentation") wins a tie against subjects ("backend", "golang"): a
`golang-testing` skill is about testing in Go. Any other tie, or a name with no keyword at all
(`atlas`, `quinn`), stays `uncategorized` rather than being guessed into the wrong place.
"""

import re
import unicodedata
from dataclasses import dataclass
from enum import Enum
from itertools import pairwise

from app.models.catalog import UNCATEGORIZED

_STRONG = 2
_WEAK = 1
_MIN_SCORE = _STRONG
_MAX_NAME_LENGTH = 200


class Tier(Enum):
    # What the item does (tests, reviews, documents...): wins a tie against a subject.
    ACTIVITY = "activity"
    # What the item is about: a technology or a business domain.
    SUBJECT = "subject"


@dataclass(frozen=True)
class Category:
    slug: str
    tier: Tier
    # Words, or two-word phrases separated by a space, that point to the category.
    strong: frozenset[str]
    weak: frozenset[str] = frozenset()


def _words(text: str) -> frozenset[str]:
    return frozenset(word.strip() for word in text.split(",") if word.strip())


CATEGORIES: tuple[Category, ...] = (
    Category(
        "testing",
        Tier.ACTIVITY,
        _words(
            "test, testing, tester, qa, qe, e2e, tdd, bdd, regression, coverage, playwright,"
            " cypress, jest, vitest, pytest, mock, mocking, smoke, uat, mutation, unit test,"
            " integration test, test plan, redbar, fixture, selenium, flaky, gherkin,"
            " cucumber, retest, dogfood, break it, quality control, memtest, syrupy, snapshot"
        ),
        _words("verifier, verify, verification, validator, validation, gate, checker, check"),
    ),
    Category(
        "code-quality",
        Tier.ACTIVITY,
        _words(
            "code review, code reviewer, code critic, code analyst, debt, pr review, pr reviewer,"
            " review pr, refactor, refactoring, refactorer, lint, linter, linting, formatter,"
            " clean code, tech debt, technical debt, simplify, code quality, static analysis,"
            " dead code,"
            " unused code, code smell, smell, ruff, eslint, prettier, biome, ast grep, semgrep,"
            " code simplifier, modernizer, moderniser, modernize, modernization, knip, bloat,"
            " codeql, anti pattern, slop, sonar, complexity, cleanliness, redundancy"
        ),
        _words(
            "review, reviewer, critic, quality, clean, cleaner, standards, style, best practices,"
            " improve, adversarial, simplifier, cleanup"
        ),
    ),
    Category(
        "debugging",
        Tier.ACTIVITY,
        _words(
            "debug, debugger, debugging, bug, bugfix, crash, troubleshoot, troubleshooter,"
            " troubleshooting, root cause, rca, error, exception, stacktrace, forensics,"
            " diagnose, diagnosis, diagnostic, diagnostics, doctor, fixer, hotfix, failure,"
            " incident, rubber duck, trace, tracing, tracer, self healing"
        ),
        _words("fix, investigator, investigate, hunter, resolver, recovery"),
    ),
    Category(
        "security",
        Tier.ACTIVITY,
        _words(
            "security, secure, insecure, vulnerability, vuln, cve, pentest, pentester,"
            " pentesting, threat, exploit, owasp, auth, authentication, authorization, oauth,"
            " jwt, secret, privacy, gdpr, ccpa, ioc, malware, recon, xss, csrf, injection, sast,"
            " dast, appsec, devsecops, firewall, waf, encryption, encrypted, reencrypt, crypto,"
            " cipher, red team, blue team, hardening, permission, identity, iam, sandbox,"
            " safety, contentsafety, guardrails, ciso, attack, attacks, reversing,"
            " anti reversing, stride, dread, sigma, bug bounty, fuzzing, frida, sicurezza,"
            " dpo, shield, active directory, entitlement, sybil"
        ),
        _words("audit, auditor, guard, guardian, warden, sentinel, defender"),
    ),
    Category(
        "performance",
        Tier.ACTIVITY,
        _words(
            "performance, perf, profiling,"
            " benchmarker, lazy loading, ttfb, cdn, compression, gzip, brotli, core web vitals,"
            " cwv, lighthouse, latency, throughput, memory leak, speed, cache invalidation,"
            " caching, load test"
        ),
        _words("fast, bottleneck, optimizer, optimization, optimize"),
    ),
    Category(
        "infrastructure",
        Tier.SUBJECT,
        _words(
            "deploy, deployer, deployment, appdeploy, docker, dockerfile, container, kubernetes,"
            " k8s, helm, terraform, iac, pulumi, ansible, ci, cd, ci cd, pipeline,"
            " github actions, gh actions, aws, azure, gcp, cloud, cloudflare, cloudfront,"
            " wrangler, vercel, netlify, heroku, digitalocean, s3, infra, infrastructure,"
            " devops, sre, monitoring, observability, prometheus, grafana, telemetry, linux,"
            " nginx, serverless, lambda, release, releasing, ship, shipper, shipping, rollout,"
            " rollback, uptime, reliability, resilience, chaos, network, networking, dns, cname,"
            " ssl, tls, bgp, ipsec, nat, ipv4, ipv6, vpn, sdwan, meraki, switching, f5,"
            " globalprotect, palo, routing, bash, logging, logger, alerting, scaling,"
            " load balancer, finops, environment, canary, healthcheck, health check,"
            " production readiness, dagger, itsm, cmdb, servicenow, dependabot, uploader,"
            " storage, backup, https, redirect"
        ),
        _words("ops, platform, build, runtime, server, deploy sync"),
    ),
    Category(
        "frontend",
        Tier.SUBJECT,
        _words(
            "frontend, front end, fe, react, reactjs, vue, vuejs, nuxt, angular, svelte,"
            " sveltekit, nextjs, next js, remix, astro, solidjs, html, html5, css, tailwind,"
            " tailwindcss, scss, sass, javascript, js, jsx, tsx, vite, webpack, dom, browser,"
            " web, website, webapp, spa, pwa, wordpress, shopify, landing, component,"
            " storybook, lit, htmx, jquery, ajax, responsive, redux, zustand, fse, block,"
            " markup, shadcn, tanstack, hero section, navigation, breadcrumb, footer,"
            " pagination, sito, browserconfig, favicon, manifest sito, webdesigner, filament,"
            " livewire, inertia, mui"
        ),
        _words("page, site, ui, section, builder"),
    ),
    Category(
        "design",
        Tier.ACTIVITY,
        _words(
            "design, ui, ux, uiux, ui ux, uxd, figma, sketch, wireframe, mockup, prototype,"
            " prototyper, prototyping, visual, typography, tipografia, color, colour, palette,"
            " icon, logo, layout, animation, animator, motion, microinteraction,"
            " microinteractions, interaction, accessibility, a11y, wcag, aria, accesslint,"
            " design system, design token, style guide, aesthetic, pixel, graphic,"
            " illustration, illustrations, art director, art, svg, canva, dark mode, theme,"
            " moodboard, spacing, grid system, transition, transizioni, lottie, interface,"
            " interfaces, stylist, alt text"
        ),
        _words("designer, style, creative, look, feel"),
    ),
    Category(
        "backend",
        Tier.SUBJECT,
        _words(
            "backend, back end, be, api, rest, restful, graphql, grpc, endpoint, microservice,"
            " fastapi, django, flask, laravel, symfony, php, rails, ruby on rails, springboot,"
            " spring, spring boot, express, nestjs, node, nodejs, deno, bun, dotnet, aspnet,"
            " websocket, webhook, middleware, openapi, swagger, ktor, jpa, hibernate, orm,"
            " queue, kafka, rabbitmq, redis, http, rpc, tenant, multi tenant, saas,"
            " api design, message broker, messaging, broker, background job, cron, socialite,"
            " octane, frankenphp, eloquent, gateway, realtime, event bus, bus"
        ),
        _words("service, cache"),
    ),
    Category(
        "data",
        Tier.SUBJECT,
        _words(
            "database, db, dba, sql, nosql, postgres, postgresql, mysql, sqlite, mongo, mongodb,"
            " prisma, drizzle, supabase, firebase, schema, migration, query, etl, elt, dbt,"
            " warehouse, bigquery, snowflake, clickhouse, spark, airflow, dag, pandas, numpy,"
            " narwhals, polars, dataframe, analytics, data, dataset, csv, json, xml, excel,"
            " spreadsheet, visualization, viz, dashboard, chart, bi, statistics, stats,"
            " jupyter, notebook, stata, index, indexing, scraper, scraping, crawler, crawl,"
            " apify, ingest, ingestion, parser, parsing, export, d1, forecast, forecasting,"
            " amplitude, mixpanel, tables, table, data science"
        ),
        _words("analyst, analysis, analyzer, report, reporter, reporting, tracking, extractor"),
    ),
    Category(
        "ai-engineering",
        Tier.SUBJECT,
        _words(
            "ml, llm, ai engineer, ai engineering, machine learning, deep learning, rag,"
            " embedding, vector, prompt, prompting, prompt engineer, fine tune, finetune,"
            " finetuning, pytorch, tensorflow, keras, huggingface, transformer, inference,"
            " training, eval, evaluation, evaluator, benchmark, openai, anthropic, gemini, gpt,"
            " langchain, langgraph, llamaindex, chunking, chunker, retrieval, retriever,"
            " reranking, semantic, nlp, neural, gan, reinforcement, computer vision, vision,"
            " classifier, classification, mlops, ai ml, karpathy, tokenizer, llm judge,"
            " multimodal, notebooklm, grounded, hallucination, sycophancy, anti sycophancy,"
            " embeddings, ollama, local llm"
        ),
        _words("ai, ia, model, intelligence, learning, judge"),
    ),
    Category(
        "agent-workflows",
        Tier.SUBJECT,
        _words(
            "orchestrator, orchestration, orchestrate, multi agent, subagent, sub agent, swarm,"
            " autopilot, autonomous, ralph, loop, harness, mcp, claude, claude code, codex,"
            " copilot, cursor, gsd, bmad, bmod, speckit, spec kit, openspec, sdd, sddpro,"
            " spec driven, context, context7, memory, session, handoff, handover, hook,"
            " slash command, skill, skill creator, coordinator, dispatcher, delegate,"
            " delegation, persona, npl, antigravity, compact, compaction, checkpoint, resume,"
            " continue, continuous, iterative, self improve, self improving, tasker,"
            " command creator, agentflow, agentmail, agentphone, agentfolio, nanoclaw, repl,"
            " rules distill, wrap up"
        ),
        _words(
            "agent, workflow, team, automation, auto, parallel, executor, runner, manager, task,"
            " command, mode, rules, instructions"
        ),
    ),
    Category(
        "version-control",
        Tier.ACTIVITY,
        _words(
            "git, github, gitlab, bitbucket, commit, committer, conventional commit, pr,"
            " pull request, merge, rebase, branch, branching, worktree, changelog, gh, monorepo,"
            " turborepo, repo, repository, diff, cherry pick, versioning, semver, wayback,"
            " pre push, push, pull, version control, lefthook"
        ),
        _words("sync, history, tag"),
    ),
    Category(
        "architecture",
        Tier.ACTIVITY,
        _words(
            "architect, architecture, architectural, arch, system design, ddd, domain driven,"
            " clean architecture, hexagonal, design pattern, design patterns, scalability, adr,"
            " decision record, c4, event driven, cqrs, modular, structure, blueprint, scaffold,"
            " scaffolder, scaffolding, skeleton, boilerplate, starter, decompose, wiring"
        ),
        _words("patterns, pattern, system, domain"),
    ),
    Category(
        "documentation",
        Tier.ACTIVITY,
        _words(
            "docs, doc, documentation, documenter, documentor, readme, wiki, docstring, jsdoc,"
            " technical writer, technical writing, tutorial, guide, manual, handbook,"
            " knowledge base, explainer, explain, diagram, mermaid, quarto, mkdocs, docusaurus,"
            " onboarding, onboard, walkthrough, glossary, commenter, code commenter, toc,"
            " overleaf, latex, documenti"
        ),
        _words("writer, writing, comment, notes"),
    ),
    Category(
        "writing",
        Tier.ACTIVITY,
        _words(
            "content, copywriter, copywriting, copy, article, blog, blogger, post, humanizer,"
            " humanize, editor, editing, proofread, proofreader, grammar, typo, storyteller,"
            " storytelling, story, narrative, narrator, tone, translator, translation,"
            " translate, localization, localize, i18n, l10n, author, essay, newsletter, script,"
            " scriptwriter, screenwriter, ghostwriter, lexical, rewrite, rewriter, summarizer,"
            " summarize, summary, paraphrase, drafter, draft, prose, readability, microcopy,"
            " lore, crosspost, book, stenographer, scribe, recap, faq, headline, heading"
        ),
        _words("writer, writing, write, text, voice, reader"),
    ),
    Category(
        "marketing",
        Tier.SUBJECT,
        _words(
            "marketing, marketer, seo, sem, serp, keyword, ad, ads, advertising, campaign,"
            " brand, branding, social, social media, instagram, tiktok, linkedin, twitter,"
            " reddit, youtube, growth, cro, conversion, funnel, email marketing, outreach,"
            " audience, competitor, competitive, market, go to market, gtm, positioning,"
            " launch, influencer, ga4, gtag, gsc, utm, sitemap, eeat, backlink, long tail,"
            " geo, aeo, landing page, testimonials, meta ads, google ads, ghl, cmo, persuasion,"
            " persuasive, viral, trend, hreflang, robots txt, noindex, canonical, internal"
            " linking, disavow, cannibalization, rich results, jsonld, structured data,"
            " schema markup, hubspot, activecampaign, referral, affiliate, churn, retention,"
            " engagement, community, value prop, awareness, promote, cta, ymyl, link building,"
            " url inspection, search console, sponsored"
        ),
        _words("content, strategist, strategy, channel, attribution, acquisition, links"),
    ),
    Category(
        "product-management",
        Tier.ACTIVITY,
        _words(
            "product, product manager, product owner, pm, po, prd, requirements, requirement,"
            " roadmap, backlog, user story, epic, sprint, scrum, agile, kanban, jira, linear,"
            " asana, trello, ticket, issue, triage, spec, specification, planning, planner,"
            " plan, taskplanner, brainstorm, brainstorming, ideation, ideate, idea, feature"
            " request, okr, milestone, retro, retrospective, standup, stand up, estimation,"
            " estimate, stakeholder, project manager, project management, raci, brief,"
            " clarify, clarifier, interview, grill, grilling, elicitor,"
            " prioritizer, prioritization, user journey, journey, decision matrix, mvp"
        ),
        _words("project, feature, progress, tracker, status, scope, decision, discovery"),
    ),
    Category(
        "research",
        Tier.ACTIVITY,
        _words(
            "research, researcher, investigation, citation, cite, fact check, fact checker,"
            " factcheck, literature, paper, arxiv, scholar, academic, bibliography, bib, survey,"
            " deep research, sources, source, evidence, hypothesis, synthesis, synthesizer,"
            " insight, explore, explorer, exploration, exploring, scout, compare, comparison,"
            " question miner, intelligence gathering"
        ),
        _words("analyst, analysis, investigator, knowledge, search, finder, discover"),
    ),
    Category(
        "business",
        Tier.SUBJECT,
        _words(
            "business, finance, financial, accounting, accountant, budget, billing, invoice,"
            " payment, payroll, pricing, revenue, revops, sales, crm, leads, lead generation,"
            " customer, customer success, support, helpdesk, legal, lawyer, advogado, contract,"
            " compliance, regulatory, policy, disclaimer, terms conditions, ceo, cfo, coo, cto,"
            " cio, cco, cko, cpa, vp, chief, chief of staff, executive, startup, founder,"
            " investor, investment, trading, trader, broker, stock, option, option chain,"
            " portfolio, tax, hr, hiring, recruiter, recruiting, talent, staffing, employee,"
            " compensation, benefits, procurement, operations, negotiation, proposal, pitch,"
            " kpi, ecommerce, marketplace, retail, inventory, closer, consultant, consulting,"
            " logistics, shipping order, cash flow, stripe, paytm, zerodha, upstox, fyers,"
            " dhan, angelone, alpha vantage, polymarket, governance, industrial relation,"
            " cpq, wholesale, dealer, cargo, ledger, expenditure, order, production planning,"
            " production scheduling, cost"
        ),
        _words("strategy, management, director, advisor, risk, people"),
    ),
    Category(
        "mobile",
        Tier.SUBJECT,
        _words(
            "mobile, android, ios, iphone, ipad, swift, swiftui, kotlin, flutter, dart,"
            " react native, expo, xamarin, maui, jetpack, jetpack compose, objective c, apple,"
            " app store, play store, watchos, avalonia, appium"
        ),
    ),
    Category(
        "developer-tools",
        Tier.SUBJECT,
        _words(
            "cli, terminal, vscode, intellij, ide, intellisense, neovim, vim, emacs, extension,"
            " chrome extension, electron, desktop, toolchain, tooling, toolsmith, pnpm, yarn,"
            " npm, installer, powershell, windows, dev container, devcontainer, dotfiles,"
            " zsh, tmux, snippet, template engine, code navigator, navigate code,"
            " code understanding, code search"
        ),
        _words("tool, tools, setup, config, configure"),
    ),
    Category(
        "programming-languages",
        Tier.SUBJECT,
        _words(
            "python, py, golang, go, rust, java, cpp, c++, csharp, c#, ruby, perl, scala,"
            " elixir, erlang, haskell, clojure, lua, zig, julia, fortran, cobol, typescript, ts,"
            " concurrency, async, generics, typing, type, types, compiler, wasm, webassembly,"
            " jvm, gradle, maven, cargo, pip, uv, dependency, deps, package, library, sdk, enum,"
            " enums, arm, embedded, firmware, cortex"
        ),
        _words("coder, coding, developer, programming, language, best practices"),
    ),
    Category(
        "productivity",
        Tier.SUBJECT,
        _words(
            "pdf, docx, word, pptx, ppt, powerpoint, slides, slide, presentation, xlsx, gmail,"
            " email, mail, calendar, meeting, notion, obsidian, todo, note, journal, gws,"
            " google workspace, drive, file, folder, organizer, organize, whatsapp, slack,"
            " telegram, discord, reminder, schedule, scheduler, personal assistant,"
            " assistant, productivity, daily briefing, briefing, airtable, apple notes,"
            " document processing, call prep, meditation"
        ),
    ),
    Category(
        "media",
        Tier.SUBJECT,
        _words(
            "image, photo, picture, video, audio, music, muzik, sound, podcast, speech, tts,"
            " stt, transcription, transcribe, transcriber, remotion, ffmpeg, 3d, threejs,"
            " three js, blender, render, rendering, camera, thumbnail, gif, media, generative"
            " art, dalle, midjourney, stable diffusion, voicelive, avatar, heygen, elevenlabs,"
            " faceswap, manim, shader, shaders, daw, videodb, ltx2, effect, vfx, screenshot,"
            " screenshots"
        ),
        _words("voice"),
    ),
    Category(
        "games",
        Tier.SUBJECT,
        _words(
            "game, gaming, gamedev, gameplay, gameclient, gameengine, unity, unreal, godot,"
            " phaser, sprite, level design, npc, roguelike, puzzle, chess, dnd, combat,"
            " quest, encounter, encounters"
        ),
    ),
    Category(
        "science",
        Tier.SUBJECT,
        _words(
            "math, mathematics, mathematical, physics, chemistry, biology, bioinformatics,"
            " biomathematics, science, sciences, scientific, scientist, healthcare,"
            " medical, medicine, clinical, cdss, education, teacher, tutor, teaching, student,"
            " course, lesson, quiz, curriculum, quantum, astronomy, astropy, genomics, lean,"
            " proof, theorem, simulation, algorithm, algorithmic, geometry"
        ),
    ),
)

# Non-English words seen in the catalog -> the English word they stand for.
_TRANSLATIONS: dict[str, str] = {
    # Italian
    "agente": "agent",
    "orchestratore": "orchestrator",
    "legale": "legal",
    "legalese": "legal",
    "giuridica": "legal",
    "ricerca": "research",
    "ricercatore": "researcher",
    "analista": "analyst",
    "analisi": "analysis",
    "codice": "code",
    "statico": "static",
    "animazioni": "animation",
    "pacchetto": "package",
    "sviluppo": "development",
    "licenza": "license",
    "attribuzione": "attribution",
    "validazione": "validation",
    "semplificatore": "simplifier",
    "stesura": "draft",
    "localizzata": "localize",
    "normativo": "regulatory",
    "contesto": "context",
    "ridondanze": "redundancy",
    "scrittore": "writer",
    "revisore": "reviewer",
    "sintesi": "synthesis",
    "bozze": "draft",
    "contenuto": "content",
    "pianificatore": "planner",
    "pagine": "page",
    "leggibilita": "readability",
    "tono": "tone",
    "termini": "terms",
    "condizioni": "conditions",
    "informativa": "privacy",
    "trattamento": "processing",
    "affiliazioni": "affiliate",
    "persuasiva": "persuasive",
    "geometriche": "geometry",
    "convertitore": "converter",
    "icone": "icon",
    "lessicale": "lexical",
    "lessico": "lexical",
    "strutturato": "structured",
    "stagionalita": "trend",
    # Spanish / Portuguese
    "arquitecto": "architect",
    "arquiteto": "architect",
    "investigador": "researcher",
    "finanzas": "finance",
    "contable": "accounting",
    "compras": "procurement",
    "operaciones": "operations",
    "producto": "product",
    "talento": "talent",
    "validador": "validator",
    "cliente": "customer",
    "consultor": "consultant",
    "asistente": "assistant",
    "sistemas": "systems",
    "ferramenta": "tool",
    "adaptador": "adapter",
    "pesimista": "critic",
    "estetico": "aesthetic",
    "estrategia": "strategy",
    "especialista": "specialist",
    "criminal": "legal",
    # Turkish
    "uzmani": "expert",
    "uzman": "expert",
    "arastirmaci": "researcher",
    "pazar": "market",
    "pazaryeri": "marketplace",
    "butce": "budget",
    "planlayici": "planner",
    "grafik": "graphic",
    "tasarimci": "designer",
    "teklif": "proposal",
    "hedef": "target",
    "kitle": "audience",
    "bayi": "dealer",
    "bayilik": "dealer",
    "toptan": "wholesale",
    "finans": "finance",
    "fiyatlama": "pricing",
    "hukuk": "legal",
    "uyum": "compliance",
    "kalite": "quality",
    "kontrol": "control",
    "kargo": "cargo",
    "siparis": "order",
    "nakit": "cash",
    "akisi": "flow",
    "uretim": "production",
    "planlama": "planning",
    "reklam": "ad",
    "metin": "copy",
    "yazari": "writer",
    "yazim": "writing",
    "editoru": "editor",
    "sosyal": "social",
    "medya": "media",
    "rakip": "competitor",
    "musteri": "customer",
    "topluluk": "community",
    "otomasyon": "automation",
    "analitik": "analytics",
    "analisti": "analyst",
    "marka": "brand",
    "produksiyon": "production",
    "senaristi": "scriptwriter",
}

_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_SEPARATORS = re.compile(r"[^a-z0-9+#]+")
_TIERS = {category.slug: category.tier for category in CATEGORIES}
CATEGORY_SLUGS = frozenset(_TIERS)


def _fold(text: str) -> str:
    # The Turkish dotless i has no decomposition; every other letter just loses its accents.
    text = text.replace("\u0131", "i").replace("\u0130", "I")
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def tokenize(name: str) -> list[str]:
    """English lower-case words of a name: `AWSSpecialist` -> `["aws", "specialist"]`."""
    spaced = _CAMEL.sub(" ", _fold(name[:_MAX_NAME_LENGTH]))
    words = [word for word in _SEPARATORS.split(spaced.lower()) if word]
    return [_TRANSLATIONS.get(word, word) for word in words]


def _terms(words: list[str]) -> set[str]:
    terms = set(words)
    terms.update(f"{first} {second}" for first, second in pairwise(words))
    return terms


def _weight(category: Category, term: str) -> int:
    # A plural counts like its singular: `tests`, `images`, `analyses`...
    for candidate in dict.fromkeys((term, term.removesuffix("s"), term.removesuffix("es"))):
        if candidate in category.strong:
            return _STRONG
        if candidate in category.weak:
            return _WEAK
    return 0


def scores(name: str) -> dict[str, int]:
    """Score of every category with at least one keyword in `name`."""
    terms = _terms(tokenize(name))
    result: dict[str, int] = {}
    for category in CATEGORIES:
        score = sum(_weight(category, term) for term in terms)
        if score:
            result[category.slug] = score
    return result


def categorize(name: str) -> str:
    """The slug of the category `name` clearly belongs to, or `uncategorized`."""
    scored = scores(name)
    best = max(scored.values(), default=0)
    if best < _MIN_SCORE:
        return UNCATEGORIZED
    leaders = [slug for slug, score in scored.items() if score == best]
    if len(leaders) > 1:
        leaders = [slug for slug in leaders if _TIERS[slug] is Tier.ACTIVITY]
    return leaders[0] if len(leaders) == 1 else UNCATEGORIZED
