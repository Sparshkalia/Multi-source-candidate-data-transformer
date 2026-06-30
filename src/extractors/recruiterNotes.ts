import { SourceRecord } from '../types';

export function extractRecruiterNotes(rawData: string): SourceRecord {
  const record: SourceRecord = {
    source_name: 'Recruiter Notes',
    source_type: 'unstructured',
    weight: 0.5,
    emails: [],
    phones: [],
    skills: [],
    experience: [],
    education: [],
  };

  // Simple heuristics for unstructured text
  // 1. Emails
  const emailRegex = /([a-zA-Z0-9._-]+@[a-zA-Z0-9._-]+\.[a-zA-Z0-9_-]+)/gi;
  let match;
  while ((match = emailRegex.exec(rawData)) !== null) {
    record.emails!.push({ value: match[1], method: 'regex_match' });
  }

  // 2. Phones (simple regex, robust normalization happens later)
  const phoneRegex = /(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}/g;
  while ((match = phoneRegex.exec(rawData)) !== null) {
    record.phones!.push({ value: match[0], method: 'regex_match' });
  }

  // 3. Name (heuristic: assume first line or words before email)
  const lines = rawData.split('\n').map(l => l.trim()).filter(Boolean);
  if (lines.length > 0) {
    // A very naive approach: first non-empty line might be the candidate name if it's short
    if (lines[0].length < 50 && !lines[0].includes('@')) {
      record.full_name = { value: lines[0], method: 'heuristic_first_line' };
    }
  }

  // 4. Skills (keyword matching from a known dictionary, or just extracting common ones)
  const knownSkills = ['java', 'python', 'javascript', 'typescript', 'react', 'node', 'sql', 'aws', 'docker', 'kubernetes', 'c++', 'c#', 'go', 'rust'];
  const lowerText = rawData.toLowerCase();
  
  for (const skill of knownSkills) {
    // Regex with word boundaries
    const skillRegex = new RegExp(`\\b${skill.replace('+', '\\+')}\\b`, 'i');
    if (skillRegex.test(lowerText)) {
      record.skills!.push({ name: skill, method: 'keyword_extraction' });
    }
  }

  return record;
}
