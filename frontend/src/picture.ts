/** Pictures the person picks. Nothing here sends anything. */

// Small enough to send, large enough to read small print.
const LONGEST_SIDE = 1800;
const MAX_BASE64 = 1_900_000;

/** Opens a picture file. Fails when it is not a picture. */
export async function openPicture(file: File): Promise<HTMLImageElement> {
  const address = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error("unreadable file"));
    reader.readAsDataURL(file);
  });
  const picture = new Image();
  picture.src = address;
  await picture.decode();
  return picture;
}

/**
 * A new, smaller JPEG in base64, with the top part painted black. Drawing it
 * again also drops what the phone added, such as the place and the time.
 */
export function toJpeg(picture: HTMLImageElement, hiddenPart: number): string {
  const { naturalWidth, naturalHeight } = picture;
  const scale = Math.min(
    1,
    LONGEST_SIDE / Math.max(naturalWidth, naturalHeight),
  );
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(naturalWidth * scale);
  canvas.height = Math.round(naturalHeight * scale);
  const context = canvas.getContext("2d");
  if (!context) throw new Error("no canvas");
  // A see-through picture would turn black.
  context.fillStyle = "white";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.drawImage(picture, 0, 0, canvas.width, canvas.height);
  context.fillStyle = "black";
  context.fillRect(0, 0, canvas.width, Math.ceil(canvas.height * hiddenPart));
  for (const quality of [0.85, 0.6, 0.35]) {
    const data = canvas.toDataURL("image/jpeg", quality).split(",")[1];
    if (data.length <= MAX_BASE64) return data;
  }
  throw new Error("picture too large");
}
