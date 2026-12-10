"""Opt-in screenshot-based UI. main.py and data modules are unchanged."""
from original_main_window import OriginalUIApp
from original_ui_layout import install_column_layout


if __name__ == '__main__':
    app = OriginalUIApp()
    install_column_layout(app)
    app.mainloop()
