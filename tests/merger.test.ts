import { mergeRecords } from '../src/engine/merger';
import { SourceRecord } from '../src/types';

describe('Merger', () => {
  it('merges records prioritizing by weight', () => {
    const highConfidence: SourceRecord = {
      source_name: 'ATS',
      source_type: 'structured',
      weight: 1.0,
      candidate_id: '123',
      full_name: { value: 'High Confidence Name', method: 'direct' },
      emails: [{ value: 'high@example.com', method: 'direct' }],
    };

    const lowConfidence: SourceRecord = {
      source_name: 'Notes',
      source_type: 'unstructured',
      weight: 0.5,
      candidate_id: '456',
      full_name: { value: 'Low Confidence Name', method: 'regex' },
      emails: [{ value: 'low@example.com', method: 'regex' }],
      skills: [{ name: 'java', method: 'regex' }]
    };

    const profile = mergeRecords([lowConfidence, highConfidence]);

    expect(profile?.full_name).toBe('High Confidence Name');
    expect(profile?.candidate_id).toBe('123');
    // Emails unioned
    expect(profile?.emails).toContain('high@example.com');
    expect(profile?.emails).toContain('low@example.com');
    // Skills captured
    expect(profile?.skills[0].name).toBe('java');
  });

  it('deduplicates emails and phones', () => {
    const r1: SourceRecord = {
      source_name: 'S1', source_type: 'structured', weight: 1.0,
      emails: [{ value: 'test@test.com', method: 'd' }],
      phones: [{ value: '415-893-8472', method: 'd' }]
    };
    const r2: SourceRecord = {
      source_name: 'S2', source_type: 'structured', weight: 0.8,
      emails: [{ value: 'TEST@TEST.COM', method: 'd' }],
      phones: [{ value: '(415) 893-8472', method: 'd' }]
    };

    const profile = mergeRecords([r1, r2]);
    expect(profile?.emails).toHaveLength(1);
    expect(profile?.phones).toHaveLength(1);
    expect(profile?.phones[0]).toBe('+14158938472');
  });
});
