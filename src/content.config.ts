import { defineCollection } from "astro:content";
import { docsLoader, i18nLoader } from "@astrojs/starlight/loaders";
import { docsSchema, i18nSchema } from "@astrojs/starlight/schema";
import { starlightTagsExtension } from "starlight-tags/schema";
import { z } from "astro/zod";

export const collections = {
  docs: defineCollection({
    loader: docsLoader(),
    schema: docsSchema({
      extend: starlightTagsExtension,
    }),
  }),
  i18n: defineCollection({
    loader: i18nLoader(),
    schema: i18nSchema({
      extend: z.object({
        "starlightTags.totalTags": z.string().optional(),
        "starlightTags.pagesTagged": z.string().optional(),
        "starlightTags.tagCloud": z.string().optional(),
        "starlightTags.alphabeticalIndex": z.string().optional(),
        "starlightTags.allTags": z.string().optional(),
        "starlightTags.page": z.string().optional(),
        "starlightTags.pages": z.string().optional(),
        "starlightTags.pageTags": z.string().optional(),
        "starlightTags.taggedPrefix": z.string().optional(),
        "starlightTags.relatedTags": z.string().optional(),
        "starlightTags.pagesWithTag": z.string().optional(),
        "starlightTags.related": z.string().optional(),
        "starlightTags.path": z.string().optional(),
        "starlightTags.pagination.label": z.string().optional(),
        "starlightTags.pagination.page": z.string().optional(),
        "starlightTags.pagination.of": z.string().optional(),
        "starlightTags.pagination.previous": z.string().optional(),
        "starlightTags.pagination.next": z.string().optional(),
        "starlightTags.pagination.item": z.string().optional(),
        "starlightTags.pagination.items": z.string().optional(),
        "starlightTags.popularTags": z.string().optional(),
        "starlightTags.viewAllTags": z.string().optional(),
      }),
    }),
  }),
};
