import { parse } from 'csv-parse/sync';
import { SourceRecord } from '../types';

export function extractCsv(rawData: string): SourceRecord[] {
  const records = parse(rawData, {
    columns: true,
    skip_empty_lines: true,
  });

  return records.map((row: any) => {
    const record: SourceRecord = {
      source_name: 'Recruiter CSV',
      source_type: 'structured',
      weight: 0.9,
      emails: [],
      phones: [],
      skills: [],
      experience: [],
      education: [],
    };

    if (row.candidate_id || row.id) record.candidate_id = String(row.candidate_id || row.id);
    if (row.name || row.full_name) record.full_name = { value: row.name || row.full_name, method: 'direct_map' };
    
    if (row.email) record.emails!.push({ value: row.email, method: 'direct_map' });
    if (row.phone) record.phones!.push({ value: row.phone, method: 'direct_map' });
    
    if (row.current_company || row.title) {
      record.experience!.push({
        value: {
          company: row.current_company || 'Unknown',
          title: row.title || 'Unknown'
        },
        method: 'direct_map'
      });
    }

    if (row.skills) {
      const skills = row.skills.split(',').map((s: string) => s.trim()).filter(Boolean);
      for (const skill of skills) {
        record.skills!.push({ name: skill, method: 'split_comma' });
      }
    }

    return record;
  });
}
