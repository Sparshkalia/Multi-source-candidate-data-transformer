import { SourceRecord } from '../types';

export function extractAtsJson(rawData: string): SourceRecord {
  const data = JSON.parse(rawData);
  const record: SourceRecord = {
    source_name: 'ATS JSON',
    source_type: 'structured',
    weight: 1.0,
    emails: [],
    phones: [],
    skills: [],
    experience: [],
    education: [],
  };

  if (data.id) record.candidate_id = String(data.id);
  if (data.name) record.full_name = { value: data.name, method: 'direct_map' };
  
  if (data.contact) {
    if (data.contact.email) {
      record.emails!.push({ value: data.contact.email, method: 'direct_map' });
    }
    if (data.contact.phone) {
      record.phones!.push({ value: data.contact.phone, method: 'direct_map' });
    }
    if (data.contact.city || data.contact.country) {
      record.location = { 
        value: {
          city: data.contact.city,
          country: data.contact.country,
        },
        method: 'direct_map'
      };
    }
  }

  if (data.summary) {
    record.headline = { value: data.summary, method: 'direct_map' };
  }

  if (Array.isArray(data.competencies)) {
    for (const comp of data.competencies) {
      if (typeof comp === 'string') {
        record.skills!.push({ name: comp, method: 'direct_map' });
      }
    }
  }

  if (Array.isArray(data.work_history)) {
    for (const work of data.work_history) {
      record.experience!.push({
        value: {
          company: work.company_name || 'Unknown',
          title: work.job_title,
          start: work.start_date,
          end: work.end_date,
          summary: work.description
        },
        method: 'direct_map'
      });
    }
  }
  
  return record;
}
