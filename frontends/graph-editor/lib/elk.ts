/**
 * Worker de ELK del editor, cargado vía Vite: `new URL(..., import.meta.url)`
 * hace que el build emita el worker de elkjs 0.11.1 como asset del paquete
 * en vez de depender de una ruta vendorizada de la anfitriona (que la sirve
 * por el importmap/CDN, sin build). Quien monte ELK en el hilo principal
 * puede ignorar esta URL; quien lo use en un worker la pasa a
 * `workerFactory`, como ya hace la vista de notación.
 */
export const elkWorkerUrl: string = new URL(
  'elkjs/lib/elk-worker.min.js',
  import.meta.url,
).href;
