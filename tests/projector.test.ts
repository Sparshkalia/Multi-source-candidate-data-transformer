import { projectProfile } from '../src/engine/projector';
import { CanonicalProfile } from '../src/config/schema';

describe('Projector', () => {
  const mockProfile = {
    candidate_id: '123',
    full_name: 'John Doe',
    emails: ['john@example.com'],
    phones: ['+14158938472'],
    skills: [
      { name: 'java', confidence: 1, sources: ['ATS'] },
      { name: 'React js', confidence: 0.5, sources: ['Notes'] }
    ],
    provenance: [],
    experience: [],
    education: [],
    overall_confidence: 0.8
  } as unknown as CanonicalProfile;

  it('projects fields based on config', () => {
    const config = {
      fields: [
        { path: 'name', from: 'full_name', type: 'string', required: false },
        { path: 'firstEmail', from: 'emails[0]', type: 'string', required: false }
      ],
      include_confidence: true,
      on_missing: 'null' as const
    };

    const projected = projectProfile(mockProfile, config);
    expect(projected.name).toBe('John Doe');
    expect(projected.firstEmail).toBe('john@example.com');
    expect(projected.overall_confidence).toBe(0.8);
  });

  it('applies normalization', () => {
    const config = {
      fields: [
        { path: 'skills', from: 'skills[].name', type: 'string[]', normalize: 'canonical', required: false }
      ],
      include_confidence: false,
      on_missing: 'null' as const
    };

    const projected = projectProfile(mockProfile, config);
    expect(projected.skills).toEqual(['java', 'reactjs']);
    expect(projected.overall_confidence).toBeUndefined();
  });

  it('handles missing values based on config', () => {
    const config = {
      fields: [
        { path: 'missing', from: 'nonexistent', type: 'string', required: false }
      ],
      include_confidence: true,
      on_missing: 'omit' as const
    };

    const projected = projectProfile(mockProfile, config);
    expect(projected).not.toHaveProperty('missing');
  });

  it('throws on missing required values if error', () => {
    const config = {
      fields: [
        { path: 'missing', from: 'nonexistent', type: 'string', required: true }
      ],
      include_confidence: true,
      on_missing: 'error' as const
    };

    expect(() => projectProfile(mockProfile, config)).toThrow();
  });
});
