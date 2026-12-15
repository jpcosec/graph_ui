// Enlace htm/React del lienzo de notación, compartido por sus módulos .js:
// un solo binding para todo el paquete, sin depender del shell de ninguna
// anfitriona.
import React from 'react';
import htm from 'htm';
export const html = htm.bind(React.createElement);
