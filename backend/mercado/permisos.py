from rest_framework import permissions


class EsDuenoOSoloLectura(permissions.BasePermission):
    """Solo el vendedor puede editar o eliminar su publicación."""

    def has_object_permission(self, request, view, obj):
        return request.method in permissions.SAFE_METHODS or obj.vendedor_id == request.user.id
