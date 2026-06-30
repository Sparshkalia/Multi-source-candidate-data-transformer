import * as fs from 'fs';
// @ts-ignore
const pdf = require('pdf-parse');
import { SourceRecord } from '../types';
import { extractRecruiterNotes } from './recruiterNotes';

export async function extractResumePdf(filePath: string): Promise<SourceRecord> {
  const dataBuffer = fs.readFileSync(filePath);
  try {
    const data = await pdf(dataBuffer);
    
    // We reuse the unstructured text heuristics from recruiterNotes,
    // but assign it a specific source name and weight.
    const record = extractRecruiterNotes(data.text);
    record.source_name = 'PDF Resume';
    record.weight = 0.6; // Slightly higher confidence than raw notes
    
    return record;
  } catch (err: any) {
    throw new Error(`Failed to parse PDF: ${err.message}`);
  }
}
