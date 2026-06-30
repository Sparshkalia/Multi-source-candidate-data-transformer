import { CanonicalProfile, OutputConfig } from '../config/schema';
import { normalizePhone, canonicalizeSkill } from './normalizer';

function getNestedValue(obj: any, path: string): any {
  if (!path) return undefined;
  
  // Handle array indexing like 'emails[0]' or 'skills[].name'
  // For 'skills[].name', we need to map over the array
  if (path.includes('[]')) {
    const [arrayPath, itemPath] = path.split('[].');
    const arrayObj = getNestedValue(obj, arrayPath);
    if (Array.isArray(arrayObj)) {
      return arrayObj.map(item => itemPath ? getNestedValue(item, itemPath) : item);
    }
    return undefined;
  }

  const parts = path.replace(/\[(\d+)\]/g, '.$1').split('.');
  let current = obj;
  for (const part of parts) {
    if (current === null || current === undefined) return undefined;
    current = current[part];
  }
  return current;
}

export function projectProfile(profile: CanonicalProfile, config?: OutputConfig): any {
  if (!config) {
    // Default projection
    return profile;
  }

  const output: any = {};

  if (config.fields) {
    for (const field of config.fields) {
      const sourcePath = field.from || field.path;
      let val = getNestedValue(profile, sourcePath);

      // Normalization
      if (val !== undefined && val !== null && field.normalize) {
        if (field.normalize === 'E164') {
          val = normalizePhone(val) || val;
        } else if (field.normalize === 'canonical') {
          if (Array.isArray(val)) {
            val = val.map(canonicalizeSkill);
          } else {
            val = canonicalizeSkill(val);
          }
        }
      }

      // Handling missing values
      if (val === undefined || val === null || (Array.isArray(val) && val.length === 0 && field.required)) {
        if (config.on_missing === 'error' && field.required) {
          throw new Error(`Required field missing or empty: ${sourcePath}`);
        } else if (config.on_missing === 'omit') {
          continue;
        } else {
          val = null;
        }
      }

      output[field.path] = val;
    }
  } else {
    // If no fields specified, copy everything
    Object.assign(output, profile);
  }

  if (config.include_confidence !== false) {
    if (profile.overall_confidence !== undefined) output.overall_confidence = profile.overall_confidence;
    if (profile.provenance !== undefined) output.provenance = profile.provenance;
  } else {
    delete output.overall_confidence;
    delete output.provenance;
    // Also remove confidence from skills if present
    if (Array.isArray(output.skills)) {
      output.skills = output.skills.map((s: any) => {
        if (typeof s === 'object') {
          const { confidence, sources, ...rest } = s;
          return rest;
        }
        return s;
      });
    }
  }

  return output;
}
