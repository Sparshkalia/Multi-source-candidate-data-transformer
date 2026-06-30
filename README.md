# Eightfold Candidate Profile Transformer

A robust, deterministic pipeline to ingest candidate data from messy, conflicting sources (both structured and unstructured) and merge them into a single canonical profile. Features a dynamic projection layer to reshape the output at runtime based on a configuration file.

## Getting Started

### Prerequisites
- Node.js (v18+)

### Installation
1. Install dependencies:
   ```bash
   npm install
   ```

### Running the CLI
Use the provided `cli.ts` to run the pipeline on the sample inputs. 

```bash
npx ts-node src/cli.ts -i sample_data/ats.json sample_data/recruiter.csv sample_data/notes.txt -c sample_data/custom_config.json
```

**Options:**
- `-i, --inputs <files...>`: Specify the input files (JSON, CSV, TXT)
- `-c, --config <file>`: Optional JSON config file to project and reshape the output

### Running Tests
To run the unit tests:
```bash
npm run test
# or
npx jest
```

## Design Highlights
- **Conflict Resolution**: Data is merged by prioritizing structured sources over unstructured ones. For array fields like emails and phones, we take the union and deduplicate.
- **Normalization**: Phone numbers are strictly normalized to E.164 using `google-libphonenumber`. Skills are canonicalized by lowercasing and stripping special characters.
- **Dynamic Projection Layer**: The output can be entirely reshaped using a JSON config file at runtime, changing field paths, types, required flags, and handling missing data gracefully.
- **Robustness**: If a required field is missing (based on config), it will throw an error or omit the field depending on the `on_missing` strategy.

## Extensibility
To add a new data source, simply create a new extractor in `src/extractors/` that implements the `SourceRecord` schema, and add it to the routing logic in `src/extractors/index.ts`.
