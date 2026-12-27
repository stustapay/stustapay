export const downloadBlobUrl = (blobUrl: string, filename: string) => {
  const link = document.createElement("a");
  link.setAttribute("href", blobUrl);
  link.setAttribute("download", filename);
  link.click();
  link.remove();
  // revoking synchronously can cancel the download in some browsers, so give it a moment to start
  setTimeout(() => window.URL.revokeObjectURL(blobUrl), 1000);
};

export const downloadBlob = (blob: Blob, filename: string) => {
  downloadBlobUrl(window.URL.createObjectURL(blob), filename);
};
