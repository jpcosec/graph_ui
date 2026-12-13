"""Las funciones antes marcadas PLR0913 reciben un objeto de parámetros (<=5 args)."""
import inspect
from dataclasses import FrozenInstanceError, is_dataclass

import pytest
from mindmap import compiler, models_service, projection_views, sldb_adapter, workspace_routes


def _arg_count(fn):
    params = list(inspect.signature(fn).parameters.values())
    return len([p for p in params if p.name != "self"])


def test_plr0913_functions_receive_param_objects():
    targets = [
        compiler._plan_documents, compiler._plan_one_document, compiler._plan_validate_ref,
        compiler._plan_classify, compiler._compile_apply,
        models_service.fields_add, projection_views._notation, sldb_adapter.write_document,
        workspace_routes.WorkspaceRoutes._edit_field_relation,
        workspace_routes.WorkspaceRoutes._apply_field_relation,
        workspace_routes.WorkspaceRoutes._edit_relation_doc_relation,
        workspace_routes.WorkspaceRoutes._check_relation_doc_type,
        workspace_routes.WorkspaceRoutes._matching_relation_docs,
        workspace_routes.WorkspaceRoutes._remove_relation_doc,
        workspace_routes.WorkspaceRoutes._create_relation_doc,
        workspace_routes.WorkspaceRoutes._classify_link,
    ]
    assert all(_arg_count(fn) <= 5 for fn in targets)


def test_param_objects_are_frozen_dataclasses():
    params = models_service.FieldAddParams("BoardDoc", "priority")
    assert (params.field_type, params.description, params.default) == ("str", "", "")
    with pytest.raises(FrozenInstanceError):
        params.field_name = "otra"
    write = sldb_adapter.WriteDocumentParams("store", "M", "n", params_path(), {}, exists=False)
    with pytest.raises(FrozenInstanceError):
        write.exists = True
    assert is_dataclass(compiler._PlanContext) and compiler._PlanContext.__dataclass_params__.frozen
    assert is_dataclass(projection_views._NotationContext)
    assert is_dataclass(workspace_routes._RelationEdit)


def params_path():
    from pathlib import Path
    return Path("n.md")


def test_resolved_node_doc_defaults_and_mutation():
    doc = workspace_routes.ResolvedNodeDoc(model_name="M", name="n")
    assert doc.payload == {} and doc.semantic_tags == [] and doc.path == ""
    doc.payload = {"id": "n"}  # el documento resuelto se completa tras construirse
    assert doc.payload == {"id": "n"}
