import React, {createContext, useContext, useEffect} from 'react';
import {useDocumentsFacet} from './documents.js';
import {useModelsFacet} from './models.js';
import {useDraftFacet} from './draft.js';
import {useProjectionsFacet} from './projections.js';

const SourceContext = createContext(null);

// Composes the data facets (documents/models/draft/projections) behind a
// single context so App (and any future view) consumes one source layer
// instead of owning fetch/mutation state itself.
// storageKey es el prefijo de las claves de localStorage de esta instancia
// ('kb' por defecto = las claves de siempre de graph_ui; un panel embebido
// pasa el suyo para no pisar a la anfitriona ni a otro panel).
export function SourceProvider({request, storageKey = 'kb', children}) {
  const documents = useDocumentsFacet(request);
  const models = useModelsFacet(request, documents);
  const draft = useDraftFacet(request, models, documents, storageKey);
  const projections = useProjectionsFacet(documents, storageKey);

  useEffect(() => { documents.reload(); }, [documents.reload]);

  const dirtyAny = documents.dirty || draft.pending > 0;
  const value = {documents, models, draft, projections, status: documents.status, error: documents.error,
    reload: documents.reload, dirtyAny};
  return React.createElement(SourceContext.Provider, {value}, children);
}

export function useSource() {
  return useContext(SourceContext);
}
