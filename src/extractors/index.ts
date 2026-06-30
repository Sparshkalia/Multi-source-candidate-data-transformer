import * as fs from 'fs';
import * as path from 'path';
import { SourceRecord } from '../types';
import { extractAtsJson } from './atsJson';
import { extractCsv } from './csv';
import { extractRecruiterNotes } from './recruiterNotes';
import { extractResumePdf } from './resumePdf';

export async function ingestFile(filePath: string): Promise<SourceRecord[]> {
  if (!fs.existsSync(filePath)) {
    console.warn(`[WARN] File not found: ${filePath}`);
    return [];
  }

  const ext = path.extname(filePath).toLowerCase();

  try {
    if (ext === '.pdf') {
      const record = await extractResumePdf(filePath);
      return [record];
    }
    
    // For text-based formats, read synchronously
    const rawData = fs.readFileSync(filePath, 'utf-8');

    if (ext === '.json') {
      return [extractAtsJson(rawData)];
    } else if (ext === '.csv') {
      return extractCsv(rawData);
    } else if (ext === '.txt') {
      return [extractRecruiterNotes(rawData)];
    } else {
      console.warn(`[WARN] Unsupported file extension: ${ext} for file ${filePath}`);
      return [];
    }
  } catch (err: any) {
    console.error(`[ERROR] Failed to extract data from ${filePath}: ${err.message}`);
    return [];
  }
}
