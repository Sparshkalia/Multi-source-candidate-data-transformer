import { z } from 'zod';

export const LocationSchema = z.object({
  city: z.string().optional(),
  region: z.string().optional(),
  country: z.string().length(2).optional(), // ISO-3166 alpha-2
});

export const LinksSchema = z.object({
  linkedin: z.string().url().optional(),
  github: z.string().url().optional(),
  portfolio: z.string().url().optional(),
  other: z.array(z.string().url()).default([]),
});

export const SkillSchema = z.object({
  name: z.string(),
  confidence: z.number().min(0).max(1),
  sources: z.array(z.string()),
});

export const ExperienceSchema = z.object({
  company: z.string(),
  title: z.string().optional(),
  start: z.string().regex(/^\d{4}-\d{2}$/).optional(), // YYYY-MM
  end: z.string().regex(/^\d{4}-\d{2}$/).optional(),
  summary: z.string().optional(),
});

export const EducationSchema = z.object({
  institution: z.string(),
  degree: z.string().optional(),
  field: z.string().optional(),
  end_year: z.number().optional(),
});

export const ProvenanceRecordSchema = z.object({
  field: z.string(),
  source: z.string(),
  method: z.string(),
});

export const CanonicalProfileSchema = z.object({
  candidate_id: z.string(),
  full_name: z.string(),
  emails: z.array(z.string().email()).default([]),
  phones: z.array(z.string()).default([]), // E.164 validated during normalization
  location: LocationSchema.optional().nullable(),
  links: LinksSchema.optional().nullable(),
  headline: z.string().nullable().optional(),
  years_experience: z.number().nullable().optional(),
  skills: z.array(SkillSchema).default([]),
  experience: z.array(ExperienceSchema).default([]),
  education: z.array(EducationSchema).default([]),
  provenance: z.array(ProvenanceRecordSchema).default([]),
  overall_confidence: z.number().min(0).max(1).default(0),
});

// Runtime Config Schema
export const FieldConfigSchema = z.object({
  path: z.string(),
  from: z.string().optional(), // canonical path, defaults to path
  type: z.string(),
  required: z.boolean().optional().default(false),
  normalize: z.string().optional(), // 'E164', 'canonical', etc.
});

export const OutputConfigSchema = z.object({
  fields: z.array(FieldConfigSchema).optional(), // if undefined, output all default fields
  include_confidence: z.boolean().default(true),
  on_missing: z.enum(['null', 'omit', 'error']).default('null'),
});

export type CanonicalProfile = z.infer<typeof CanonicalProfileSchema>;
export type OutputConfig = z.infer<typeof OutputConfigSchema>;
export type FieldConfig = z.infer<typeof FieldConfigSchema>;
