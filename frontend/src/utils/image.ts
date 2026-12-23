/** Reduz fotos/capturas antes de enviar (o servidor limita o tamanho dos pedidos). PDFs só se forem pequenos. */
export async function compressImage(file: File, maxBytes = 800_000): Promise<File> {
  if (file.type === "application/pdf") {
    if (file.size > maxBytes) throw new Error("O PDF é demasiado grande. Envie uma captura de ecrã ou uma foto.");
    return file;
  }
  if (!file.type.startsWith("image/")) throw new Error("Envie uma imagem (foto ou captura de ecrã).");
  const bmp = await createImageBitmap(file);
  let scale = Math.min(1, 1600 / Math.max(bmp.width, bmp.height));
  for (let attempt = 0; attempt < 6; attempt++) {
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(bmp.width * scale));
    canvas.height = Math.max(1, Math.round(bmp.height * scale));
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("O navegador não conseguiu preparar a imagem.");
    ctx.drawImage(bmp, 0, 0, canvas.width, canvas.height);
    const quality = Math.max(0.5, 0.85 - attempt * 0.07);
    const blob = await new Promise<Blob | null>((res) => canvas.toBlob(res, "image/jpeg", quality));
    if (blob && blob.size <= maxBytes) return new File([blob], "comprovativo.jpg", { type: "image/jpeg" });
    scale *= 0.8;
  }
  throw new Error("Não foi possível reduzir a imagem. Tente uma captura de ecrã.");
}
