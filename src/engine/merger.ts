import { CanonicalProfile } from '../config/schema';
import { SourceRecord } from '../types';
import { normalizePhone, canonicalizeSkill, normalizeDate } from './normalizer';

export function mergeRecords(records: SourceRecord[]): CanonicalProfile | null {
  if (records.length === 0) return null;

  // Sort by weight descending, so highest confidence sources come first
  records.sort((a, b) => b.weight - a.weight);

  const profile: any = {
    emails: [],
    phones: [],
    skills: [],
    experience: [],
    education: [],
    provenance: [],
    links: { other: [] },
    overall_confidence: records[0].weight // base overall confidence on the highest weighted source
  };

  const addProvenance = (field: string, source: string, method: string) => {
    profile.provenance.push({ field, source, method });
  };

  const seenEmails = new Set<string>();
  const seenPhones = new Set<string>();
  const skillMap = new Map<string, { confidence: number, sources: Set<string> }>();

  for (const record of records) {
    // 1. Scalar fields (pick first available from highest weight source)
    if (!profile.candidate_id && record.candidate_id) {
      profile.candidate_id = record.candidate_id;
      addProvenance('candidate_id', record.source_name, 'direct');
    }
    if (!profile.full_name && record.full_name) {
      profile.full_name = record.full_name.value;
      addProvenance('full_name', record.source_name, record.full_name.method);
    }
    if (!profile.headline && record.headline) {
      profile.headline = record.headline.value;
      addProvenance('headline', record.source_name, record.headline.method);
    }
    if (!profile.years_experience && record.years_experience) {
      profile.years_experience = record.years_experience.value;
      addProvenance('years_experience', record.source_name, record.years_experience.method);
    }
    if (!profile.location && record.location) {
      profile.location = record.location.value;
      addProvenance('location', record.source_name, record.location.method);
    }

    // 2. Array fields (union & deduplicate)
    if (record.emails) {
      for (const email of record.emails) {
        const lower = email.value.toLowerCase();
        if (!seenEmails.has(lower)) {
          seenEmails.add(lower);
          profile.emails.push(lower);
          addProvenance(`emails[${profile.emails.length - 1}]`, record.source_name, email.method);
        }
      }
    }

    if (record.phones) {
      for (const phone of record.phones) {
        const norm = normalizePhone(phone.value);
        if (norm && !seenPhones.has(norm)) {
          seenPhones.add(norm);
          profile.phones.push(norm);
          addProvenance(`phones[${profile.phones.length - 1}]`, record.source_name, phone.method);
        }
      }
    }

    if (record.skills) {
      for (const skill of record.skills) {
        const cName = canonicalizeSkill(skill.name);
        if (cName) {
          if (!skillMap.has(cName)) {
            skillMap.set(cName, { confidence: record.weight, sources: new Set() });
          }
          skillMap.get(cName)!.sources.add(record.source_name);
        }
      }
    }

    // Combine experience (simple append for now, can be improved to deduplicate by date/company)
    if (record.experience) {
      for (const exp of record.experience) {
        const formattedStart = exp.value.start ? normalizeDate(exp.value.start) : undefined;
        const formattedEnd = exp.value.end ? normalizeDate(exp.value.end) : undefined;
        
        profile.experience.push({
          ...exp.value,
          start: formattedStart || exp.value.start,
          end: formattedEnd || exp.value.end,
        });
        addProvenance(`experience[${profile.experience.length - 1}]`, record.source_name, exp.method);
      }
    }
  }

  // Finalize Skills
  let skillIndex = 0;
  for (const [name, data] of skillMap.entries()) {
    profile.skills.push({
      name,
      confidence: data.confidence,
      sources: Array.from(data.sources),
    });
    
    // Add provenance for this skill from all sources that provided it
    for (const source of data.sources) {
      addProvenance(`skills[${skillIndex}]`, source, 'keyword_extraction');
    }
    skillIndex++;
  }

  // Ensure default candidate_id if missing
  if (!profile.candidate_id) profile.candidate_id = `gen_${Date.now()}`;
  if (!profile.full_name) profile.full_name = "Unknown Candidate";

  return profile as CanonicalProfile;
}
