import { normalizePhone, canonicalizeSkill, normalizeDate } from '../src/engine/normalizer';

describe('Normalizer', () => {
  it('normalizes valid US phone numbers to E164', () => {
    expect(normalizePhone('415-893-8472')).toBe('+14158938472');
    expect(normalizePhone('(415) 893-8472')).toBe('+14158938472');
    expect(normalizePhone('+1 415 893 8472')).toBe('+14158938472');
  });

  it('returns null for invalid phone numbers', () => {
    expect(normalizePhone('123')).toBeNull();
    expect(normalizePhone('abc-def-ghij')).toBeNull();
  });

  it('canonicalizes skills correctly', () => {
    expect(canonicalizeSkill(' React.js ')).toBe('reactjs');
    expect(canonicalizeSkill('C++')).toBe('c++');
    expect(canonicalizeSkill('Node JS')).toBe('nodejs');
  });

  it('normalizes dates to YYYY-MM', () => {
    expect(normalizeDate('Jan 2020')).toBe('2020-01');
    expect(normalizeDate('2020-01-15')).toBe('2020-01');
    expect(normalizeDate('invalid date')).toBeNull();
  });
});
