from django import forms


class FormBase(forms.ModelForm):
    """ModelForm com as classes de formulário do template e mensagens em português."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.error_messages["required"] = "Este campo é obrigatório."
            widget = campo.widget
            if isinstance(widget, forms.CheckboxInput):
                css = "form-check-input-custom"
            elif isinstance(widget, forms.Select):
                css = "form-select-custom"
            else:
                css = "form-control-custom"
            widget.attrs["class"] = f"{widget.attrs.get('class', '')} {css}".strip()

