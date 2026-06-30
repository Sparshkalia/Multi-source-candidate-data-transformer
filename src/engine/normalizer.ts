import { PhoneNumberUtil, PhoneNumberFormat } from 'google-libphonenumber';

const phoneUtil = PhoneNumberUtil.getInstance();

export function normalizePhone(phone: string): string | null {
  try {
    // Attempt to parse, assuming US as default region if missing country code
    const number = phoneUtil.parseAndKeepRawInput(phone, 'US');
    if (phoneUtil.isValidNumber(number)) {
      return phoneUtil.format(number, PhoneNumberFormat.E164);
    }
  } catch (e) {
    // If parse fails, return null
  }
  return null;
}

export function canonicalizeSkill(skill: string): string {
  // Lowercase, trim, remove special chars like trailing dots
  return skill.toLowerCase().trim().replace(/[^a-z0-9+#]/g, '');
}

export function normalizeDate(dateStr: string): string | null {
  // YYYY-MM
  // Convert standard strings like "Jan 2020", "2020-01-15", "01/2020" to YYYY-MM
  const date = new Date(dateStr);
  if (!isNaN(date.getTime())) {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, '0');
    return `${year}-${month}`;
  }
  return null;
}
