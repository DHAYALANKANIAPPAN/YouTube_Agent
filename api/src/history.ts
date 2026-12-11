import mongoose, { Schema } from 'mongoose';
import type { History } from './app.js';

const searchSchema = new Schema({
  query: { type: String, required: true },
  normalized_query: { type: String, required: true, index: true },
  user_id: String,
  created_at: { type: Date, default: Date.now },
  result: { type: Schema.Types.Mixed, required: true },
}, { collection: 'searches', versionKey: false });
searchSchema.index({ created_at: -1 });
const Search = mongoose.model('Search', searchSchema);

export const mongoHistory: History = {
  async save(input, result) {
    const normalized_query = input.query.toLowerCase().replace(/\s+/g, ' ');
    await Search.create({ ...input, normalized_query, result });
  },
  async list(limit) {
    return Search.find({}, { query: 1, created_at: 1, 'result.best_video.title': 1 })
      .sort({ created_at: -1 }).limit(limit).lean().exec();
  },
};
