import {createHash} from "node:crypto";
import {readFile, realpath} from "node:fs/promises";
import path from "node:path";

const contained = (root, candidate) => {
  const relative = path.relative(root, candidate);
  return relative === "" || (!relative.startsWith("..") && !path.isAbsolute(relative));
};

export async function verifyLocalChapterImages(atlas, scoreDirectory, projectRoot) {
  const sourceRoot = await realpath(scoreDirectory);
  const repoRoot = await realpath(projectRoot);
  const verified = [];

  for (const chapter of atlas.chapters) {
    if (!chapter.image) continue;
    const file = await realpath(path.resolve(sourceRoot, chapter.image.path));
    if (!contained(sourceRoot, file) || !contained(repoRoot, file)) {
      throw new TypeError(`Chapter ${chapter.id} image resolves outside its score folder or EPRS repository`);
    }
    const bytes = await readFile(file);
    const sha256 = createHash("sha256").update(bytes).digest("hex");
    if (sha256 !== chapter.image.sha256.toLowerCase()) {
      throw new TypeError(`Chapter ${chapter.id} image SHA-256 does not match the score`);
    }
    verified.push({
      chapterId: chapter.id,
      path: path.relative(sourceRoot, file),
      sha256,
      alt: chapter.image.alt,
      creator: chapter.image.creator,
      license: chapter.image.license,
      sourceUrl: chapter.image.sourceUrl,
    });
  }
  return verified;
}
