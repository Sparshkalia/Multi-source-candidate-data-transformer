import { Command } from 'commander';
import * as fs from 'fs';
import { ingestFile } from './extractors';
import { mergeRecords } from './engine/merger';
import { projectProfile } from './engine/projector';
import { OutputConfigSchema, OutputConfig, CanonicalProfileSchema } from './config/schema';

const program = new Command();

program
  .name('eightfold-transformer')
  .description('Transforms candidate profiles from various sources into a canonical profile')
  .version('1.0.0')
  .requiredOption('-i, --inputs <files...>', 'Input files (JSON, CSV, TXT)')
  .option('-c, --config <file>', 'Optional JSON config file to project the output')
  .action(async (options) => {
    try {
      // 1. Ingest & Extract
      const allRecords = [];
      for (const file of options.inputs) {
        const records = await ingestFile(file);
        allRecords.push(...records);
      }

      if (allRecords.length === 0) {
        console.error('[ERROR] No valid data extracted from inputs.');
        process.exit(1);
      }

      // 2. Merge
      const canonicalProfile = mergeRecords(allRecords);
      if (!canonicalProfile) {
        console.error('[ERROR] Failed to merge records.');
        process.exit(1);
      }

      // Validate Canonical Profile
      const parsedCanonical = CanonicalProfileSchema.safeParse(canonicalProfile);
      if (!parsedCanonical.success) {
        console.error('[WARN] Canonical Profile schema validation failed:');
        console.error(JSON.stringify(parsedCanonical.error.format(), null, 2));
        // Continue anyway as we might fix it in projection
      }

      // 3. Project
      let config: OutputConfig | undefined = undefined;
      if (options.config) {
        const rawConfig = fs.readFileSync(options.config, 'utf-8');
        const parsedConfig = OutputConfigSchema.parse(JSON.parse(rawConfig));
        config = parsedConfig;
      }

      const projectedProfile = projectProfile(parsedCanonical.success ? parsedCanonical.data : canonicalProfile, config);

      // Output to stdout
      console.log(JSON.stringify(projectedProfile, null, 2));

    } catch (e: any) {
      console.error(`[FATAL] ${e.message}`);
      process.exit(1);
    }
  });

program.parse();
