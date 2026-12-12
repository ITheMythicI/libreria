from decimal import Decimal, InvalidOperation

from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    PermissionRequiredMixin,
    UserPassesTestMixin,
)
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Avg, Q
from django.shortcuts import get_object_or_404
from django.urls import reverse_lazy
from django.utils.http import urlencode
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from ordenes.models import Orden

from .forms import FormularioResena
from .models import Libro, Resena


class VistaListaLibros(ListView):
    model = Libro
    context_object_name = "libros"
    template_name = "libros/lista_libros.html"

    def get_queryset(self):
        return Libro.objects.annotate(promedio=Avg("resenas__calificacion")).order_by(
            "titulo"
        )


class VistaBusqueda(ListView):
    context_object_name = "libros"
    template_name = "libros/busqueda.html"
    paginate_by = 10

    def get_queryset(self):
        self.consulta = self.request.GET.get("q", "").strip()
        self.max_precio_str = self.request.GET.get("max", "").strip()
        self.max_precio = None
        if self.max_precio_str:
            try:
                valor = Decimal(self.max_precio_str)
                if valor >= 0:
                    self.max_precio = valor
            except InvalidOperation:
                self.max_precio = None

        if not self.consulta and self.max_precio is None:
            return Libro.objects.none()

        qs = Libro.objects.annotate(promedio=Avg("resenas__calificacion"))
        if self.consulta:
            qs = qs.filter(
                Q(titulo__unaccent__icontains=self.consulta)
                | Q(autor__unaccent__icontains=self.consulta)
            )
        if self.max_precio is not None:
            qs = qs.filter(precio__lte=self.max_precio)
        return qs.order_by("titulo")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["consulta"] = self.consulta
        context["max_precio"] = self.max_precio_str
        context["hay_filtros"] = bool(self.consulta) or self.max_precio is not None
        params = {}
        if self.consulta:
            params["q"] = self.consulta
        if self.max_precio_str:
            params["max"] = self.max_precio_str
        context["parametros_busqueda"] = urlencode(params)
        return context


class VistaDetalleLibro(DetailView):
    model = Libro
    context_object_name = "libro"
    template_name = "libros/detalle_libro.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["ya_reseno"] = (
            self.request.user.is_authenticated
            and self.object.resenas.filter(autor=self.request.user).exists()
        )
        context["ya_compro"] = (
            self.request.user.is_authenticated
            and Orden.objects.filter(
                comprador=self.request.user,
                libro=self.object,
                estado=Orden.Estado.PAGADA,
            ).exists()
        )
        context["form"] = FormularioResena()
        return context


class VistaNuevoLibro(PermissionRequiredMixin, SuccessMessageMixin, CreateView):
    model = Libro
    fields = ["titulo", "autor", "precio", "portada"]
    template_name = "libros/nuevo_libro.html"
    permission_required = "libros.add_libro"
    success_message = "Se agregó el libro al catálogo."


class VistaEditarLibro(PermissionRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Libro
    fields = ["titulo", "autor", "precio", "portada"]
    template_name = "libros/editar_libro.html"
    permission_required = "libros.change_libro"
    success_message = "Se actualizaron los datos del libro."


class VistaEliminarLibro(PermissionRequiredMixin, SuccessMessageMixin, DeleteView):
    model = Libro
    template_name = "libros/eliminar_libro.html"
    permission_required = "libros.delete_libro"
    success_url = reverse_lazy("lista_libros")
    success_message = "Se eliminó el libro del catálogo."


class VistaNuevaResena(LoginRequiredMixin, CreateView):
    model = Resena
    form_class = FormularioResena
    template_name = "libros/detalle_libro.html"
    http_method_names = ["post"]

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)
        self.libro = get_object_or_404(Libro, pk=kwargs["pk"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["libro"] = self.libro
        return context

    def form_valid(self, form):
        if self.libro.resenas.filter(autor=self.request.user).exists():
            form.add_error(None, "Ya escribiste una reseña de este libro.")
            return self.form_invalid(form)
        form.instance.libro = self.libro
        form.instance.autor = self.request.user
        return super().form_valid(form)


class VistaEditarResena(
    LoginRequiredMixin, UserPassesTestMixin, SuccessMessageMixin, UpdateView
):
    model = Resena
    form_class = FormularioResena
    template_name = "libros/editar_resena.html"
    success_message = "Se actualizó tu reseña."

    def test_func(self):
        return self.get_object().autor == self.request.user


class VistaEliminarResena(
    LoginRequiredMixin, UserPassesTestMixin, SuccessMessageMixin, DeleteView
):
    model = Resena
    template_name = "libros/eliminar_resena.html"
    success_message = "Se eliminó la reseña."

    def test_func(self):
        usuario = self.request.user
        return self.get_object().autor == usuario or usuario.has_perm(
            "libros.moderar_resenas"
        )

    def get_success_url(self):
        return self.object.libro.get_absolute_url()
