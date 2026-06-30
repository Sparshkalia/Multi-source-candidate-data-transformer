import express from 'express';
import cors from 'cors';
import multer from 'multer';
import * as fs from 'fs';
import * as path from 'path';
import { ingestFile } from './extractors';
import { mergeRecords } from './engine/merger';
import { projectProfile } from './engine/projector';

const app = express();
const port = 3000;

app.use(cors());
app.use(express.static(path.join(__dirname, '../public')));
app.use(express.json());

// Set up temporary file storage for multer
const uploadDir = path.join(__dirname, '../uploads');
if (!fs.existsSync(uploadDir)) {
  fs.mkdirSync(uploadDir);
}

const storage = multer.diskStorage({
  destination: function (req, file, cb) {
    cb(null, uploadDir);
  },
  filename: function (req, file, cb) {
    cb(null, Date.now() + '-' + file.originalname);
  }
});
const upload = multer({ storage: storage });

app.post('/api/process', upload.array('files'), async (req, res) => {
  try {
    const files = req.files as Express.Multer.File[];
    if (!files || files.length === 0) {
      return res.status(400).json({ error: 'No files uploaded.' });
    }

    const allRecords = [];
    for (const file of files) {
      // Run the pipeline ingestion on each uploaded file
      const records = await ingestFile(file.path);
      allRecords.push(...records);
    }

    if (allRecords.length === 0) {
      return res.status(400).json({ error: 'No valid data extracted from uploaded files.' });
    }

    // Merge conflicts
    const canonicalProfile = mergeRecords(allRecords);

    // Read custom config if uploaded, otherwise use default
    // We could accept a config file via upload as well, but for simplicity
    // in this UI demo, we'll just return the canonical profile directly.
    const projectedProfile = projectProfile(canonicalProfile as any);

    // Clean up temporary files
    for (const file of files) {
      fs.unlinkSync(file.path);
    }

    res.json(projectedProfile);
  } catch (error: any) {
    console.error('API Error:', error);
    res.status(500).json({ error: error.message });
  }
});

app.listen(port, () => {
  console.log(`[INFO] Server running at http://localhost:${port}`);
});
