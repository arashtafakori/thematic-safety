import tkinter as tk
from tkinter import ttk

class TableWidget(ttk.Treeview):
    def __init__(self, parent, columns, **kwargs):
        # Force specific default configuration while allowing overrides
        kwargs.setdefault('selectmode', 'extended')
        # Use 'tree headings' to show the #0 column (for the index)
        kwargs.setdefault('show', ('tree', 'headings'))
        
        super().__init__(parent, columns=columns, **kwargs)
        
        # Configure the index column (#0)
        self.heading("#0", text="#", anchor="center")
        self.column("#0", width=40, stretch=False, anchor="center")
        
        self.menu = tk.Menu(self, tearoff=0)
        self.menu.add_command(label="Copy", command=self.perform_copy)
        
        self.bind("<Button-1>", self.on_left_click)
        self.bind("<Double-1>", self.on_double_click)
        self.bind("<Button-3>", self.on_right_click)
        
        self.selected_cell_coords = None # (item_id, col_index)
        self.selection_mode = 'row' # 'row' or 'cell'

    def insert(self, parent, index, iid=None, **kw):
        """Override insert to automatically add row number to text."""
        if 'text' not in kw:
            # Calculate row number based on existing items
            # This assumes a flat list in the provided parent
            count = len(self.get_children(parent))
            kw['text'] = str(count + 1)
        
        return super().insert(parent, index, iid, **kw)

    def on_left_click(self, event):
        """Handle single click: Select row(s), set mode to row."""
        # Default Treeview handling will occur after this unless we return 'break'
        # We let it propagate to handle selection.
        region = self.identify_region(event.x, event.y)
        # Allow clicking on cell or the index column (tree) to reset to row mode
        if region == "cell" or region == "tree":
            self.selection_mode = 'row'
            self.selected_cell_coords = None

    def on_double_click(self, event):
        """Handle double click: Select cell mode."""
        region = self.identify_region(event.x, event.y)
        if region == "cell":
            row_id = self.identify_row(event.y)
            col_id = self.identify_column(event.x)
            
            if row_id and col_id:
                # col_id is like '#1' for the first data column
                col_index = int(col_id.replace('#', '')) - 1
                self.selected_cell_coords = (row_id, col_index)
                self.selection_mode = 'cell'
                # Note: Row is already selected by the preceding Button-1 event
        elif region == "tree":
            self.selection_mode = 'row'
            self.selected_cell_coords = None

    def on_right_click(self, event):
        """Handle right click: Show menu."""
        region = self.identify_region(event.x, event.y)
        if region == "cell" or region == "tree":
            row_id = self.identify_row(event.y)
            
            if row_id:
                # Logic:
                # If row is not selected, select it -> Switch to Row Mode (standard behavior)
                # If row IS selected, preserve mode (could be Cell mode from recent double click)
                
                sel = self.selection()
                if row_id not in sel:
                    self.selection_set(row_id)
                    self.selection_mode = 'row'
                
                # If we right click on 'tree' (index), ensure we are in row mode
                if region == "tree":
                    self.selection_mode = 'row'
                
                # Show menu
                self.menu.post(event.x_root, event.y_root)

    def perform_copy(self):
        """Copy based on selection mode."""
        if self.selection_mode == 'cell' and self.selected_cell_coords:
            item_id, col_idx = self.selected_cell_coords
            # Verify the item is still selected/valid (or part of selection)
            if item_id in self.selection():
                self._copy_single_cell(item_id, col_idx)
            else:
                self._copy_rows()
        else:
            self._copy_rows()

    def _copy_single_cell(self, item_id, col_idx):
        values = self.item(item_id, 'values')
        if 0 <= col_idx < len(values):
            text = str(values[col_idx])
            self._copy_to_clipboard(text)

    def _copy_rows(self):
        selected_items = self.selection()
        if not selected_items:
            return
            
        rows_text = []
        for item_id in selected_items:
            values = self.item(item_id, 'values')
            # Join columns with tab
            row_str = "\t".join(map(str, values))
            rows_text.append(row_str)
        
        # Join rows with newline
        full_text = "\n".join(rows_text)
        self._copy_to_clipboard(full_text)

    def _copy_to_clipboard(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()
