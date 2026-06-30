import { CanonicalProfile } from './config/schema';

/**
 * Represents the unified shape of data extracted from any source before merging.
 * All fields are optional because a source might not contain all information.
 */
export interface SourceRecord {
  source_name: string; // e.g. "ATS JSON", "Recruiter CSV", "Recruiter Notes"
  source_type: 'structured' | 'unstructured';
  weight: number; // 1.0 = highest confidence (e.g. ATS), 0.5 = medium (e.g. NLP)
  
  candidate_id?: string;
  full_name?: { value: string, method: string };
  emails?: Array<{ value: string, method: string }>;
  phones?: Array<{ value: string, method: string }>;
  location?: { value: NonNullable<CanonicalProfile['location']>, method: string };
  links?: { value: NonNullable<CanonicalProfile['links']>, method: string };
  headline?: { value: string, method: string };
  years_experience?: { value: number, method: string };
  skills?: Array<{ name: string, method: string }>;
  experience?: Array<{ value: NonNullable<CanonicalProfile['experience']>[0], method: string }>;
  education?: Array<{ value: NonNullable<CanonicalProfile['education']>[0], method: string }>;
}
