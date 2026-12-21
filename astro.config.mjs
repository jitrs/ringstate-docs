import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";
import starlightAeo from "astro-aeo/starlight";
import robotsTxt from "astro-robots-txt";
import starlightLinksValidator from "starlight-links-validator";
import starlightTags from "starlight-tags";
import starlightViewModes from "starlight-view-modes";
import rehypeResponsiveTables from "./src/plugins/rehype-responsive-tables.mjs";

export default defineConfig({
  site: "https://jitrs.github.io",
  base: "/ringstate-docs",
  markdown: {
    rehypePlugins: [rehypeResponsiveTables],
  },
  integrations: [
    starlight({
      title: "RingState",
      plugins: [
        starlightLinksValidator(),
        starlightViewModes(),
        starlightAeo(),
        starlightTags({
          sidebar: {
            enabled: true,
            position: "bottom",
            limit: 10,
            showCount: true,
            collapsed: true,
            showViewAllLink: true,
          },
        }),
      ],
      customCss: ["./src/styles/custom.css"],
      components: {
        Header: "./src/components/Header.astro",
        Hero: "./src/components/Hero.astro",
        PageFrame: "./src/components/PageFrame.astro",
      },
      description:
        "Unified batch, streaming, and live time-series and cross-sectional compute engine with DSL compilation and bit-exact Python & TypeScript/WASM SDKs.",
      head: [
        {
          tag: "meta",
          attrs: {
            name: "keywords",
            content:
              "anomaly-detection, batch-processing, dag, data-engineering, dataframe, dsl, feature-engineering, option-pricing, quantitative-finance, query-optimization, real-time, simd, stream-processing, streaming, time-series",
          },
        },
      ],
      defaultLocale: "root",
      locales: {
        root: {
          label: "English",
          lang: "en",
        },
        "zh-cn": {
          label: "简体中文",
          lang: "zh-CN",
        },
      },
      social: [
        {
          icon: "github",
          label: "GitHub",
          href: "https://github.com/jitrs/ringstate-docs",
        },
      ],
      sidebar: [
        {
          label: "Overview",
          translations: { "zh-CN": "了解" },
          items: [
            {
              label: "Use Cases & Mode Selection",
              slug: "introduction/overview",
              translations: { "zh-CN": "应用场景与选型" },
            },
            {
              label: "Consistency & Platform Support",
              slug: "introduction/consistency-and-languages",
              translations: { "zh-CN": "一致性与平台支持" },
            },
            {
              label: "AI-Native Design",
              slug: "introduction/ai-friendly",
              translations: { "zh-CN": "AI 原生设计" },
            },
          ],
        },
        {
          label: "Getting Started",
          translations: { "zh-CN": "上手" },
          items: [
            {
              label: "Quick Start",
              slug: "examples/quickstart",
              translations: { "zh-CN": "快速上手" },
            },
            {
              label: "Data Inputs",
              slug: "examples/inputs",
              translations: { "zh-CN": "数据接入与输入格式" },
            },
            {
              label: "Industry Presets",
              slug: "examples/presets",
              translations: { "zh-CN": "行业预置脚本" },
            },
          ],
        },
        {
          label: "Deep Dive",
          translations: { "zh-CN": "深入" },
          items: [
            {
              label: "DSL Reference",
              collapsed: true,
              translations: { "zh-CN": "DSL 手册" },
              items: [
                {
                  label: "Syntax & Explicit .over()",
                  slug: "dsl/syntax",
                  translations: { "zh-CN": "语法与显式 .over()" },
                },
                {
                  label: "Operators",
                  slug: "dsl/operators",
                  translations: { "zh-CN": "全量算子参考" },
                },
                {
                  label: "Types & Diagnostics",
                  slug: "dsl/types-and-errors",
                  translations: { "zh-CN": "类型系统与诊断码" },
                },
                {
                  label: "Language Service (LSP)",
                  slug: "dsl/lsp",
                  translations: { "zh-CN": "语言服务 (LSP)" },
                },
              ],
            },
            {
              label: "API Reference",
              collapsed: true,
              translations: { "zh-CN": "API 参考" },
              items: [
                {
                  label: "Python (ringstate-py)",
                  slug: "api/python",
                  translations: { "zh-CN": "Python (ringstate-py)" },
                },
                {
                  label: "TypeScript / WASM (ringstate-ts)",
                  slug: "api/typescript",
                  translations: { "zh-CN": "TypeScript / WASM (ringstate-ts)" },
                },
              ],
            },
          ],
        },
        {
          label: "Internals",
          collapsed: true,
          translations: { "zh-CN": "原理" },
          items: [
            {
              label: "Architecture & Engine",
              slug: "internals/architecture",
              translations: { "zh-CN": "编译架构与执行引擎" },
            },
            {
              label: "Benchmarks",
              slug: "internals/benchmarks",
              translations: { "zh-CN": "性能基准" },
            },
            {
              label: "C-MAPSS Parity & Performance",
              slug: "internals/cmapss-parity",
              translations: { "zh-CN": "C-MAPSS 一致性与性能" },
            },
          ],
        },
        {
          label: "License & Notices",
          slug: "license",
          translations: { "zh-CN": "授权与第三方声明" },
        },
        {
          label: "Issues & Feedback",
          link: "https://github.com/jitrs/ringstate-docs/issues",
          attrs: { target: "_blank", rel: "noopener" },
          translations: { "zh-CN": "问题与建议 (Issues)" },
        },
      ],
    }),
    robotsTxt({
      policy: [
        {
          userAgent: "*",
          allow: "/",
          disallow: [
            "/ringstate-docs/zen-mode/",
            "/ringstate-docs/presentation-mode/",
            "/ringstate-docs/zh-cn/zen-mode/",
            "/ringstate-docs/zh-cn/presentation-mode/",
          ],
        },
      ],
    }),
  ],
});
