import os
import subprocess
import sys
import threading
import time
import webbrowser
import tkinter.font as tkfont
from datetime import datetime
from tkinter import *
from tkinter import filedialog, ttk, messagebox
from PIL import Image, ImageDraw, ImageFont, ImageTk
import random

# --- Sound Library Import ---
try:
    import pygame
    IS_PYGAME_AVAILABLE = True
except ImportError:
    IS_PYGAME_AVAILABLE = False
    print("Warning: Pygame library not found. Sound features will be disabled.")
    print("Install it using: pip install pygame")


# --- Global Variables ---

APP_VERSION = "4.09"
current_process = None
stop_event = threading.Event()      # Event to stop the processing thread
pause_event = threading.Event()     # Event to Pause/Resume the process
clickable_file_path = None          # File path to be opened when the status label is clicked
auto_skip_errors = False            # Global flag to control error handling
monitoring_thread = None            # Thread for live folder monitoring
stop_monitoring_event = threading.Event() # Event to stop the monitoring thread
error_files = set()                 # Set to store paths of files that caused errors for the current session
tip_index = 0                       # Index for cycling through tips
tip_job = None                      # To hold the .after() job for tips
random_tips_shuffled = False        # Flag to check if random tips have been shuffled

# --- Sound System Globals ---
is_sound_on = True
last_played_sound = None # Tuple to store (sound_effect, loops) for mute/unmute functionality
stop_sound = None
pause_sound = None
error_sound = None

# --- Functions ---

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

# --- Error Log Functions ---
def add_error_file(file_path):
    """Adds a file path to the in-memory set for the current session."""
    if file_path not in error_files:
        error_files.add(file_path)

# --- Sound System Functions ---

def initialize_sound():
    """Initializes the pygame mixer and loads the sound files."""
    global stop_sound, pause_sound, error_sound, IS_PYGAME_AVAILABLE
    if not IS_PYGAME_AVAILABLE:
        return

    try:
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        
        sound_folder = resource_path("sound")
        stop_sound_path = os.path.join(sound_folder, "stop.wav")
        pause_sound_path = os.path.join(sound_folder, "pause.wav")
        error_sound_path = os.path.join(sound_folder, "error.wav")

        if os.path.exists(stop_sound_path):
            stop_sound = pygame.mixer.Sound(stop_sound_path)
        else:
            print(f"Warning: '{stop_sound_path}' not found.")

        if os.path.exists(pause_sound_path):
            pause_sound = pygame.mixer.Sound(pause_sound_path)
        else:
            print(f"Warning: '{pause_sound_path}' not found.")

        if os.path.exists(error_sound_path):
            error_sound = pygame.mixer.Sound(error_sound_path)
        else:
            print(f"Warning: '{error_sound_path}' not found.")

    except Exception as e:
        print(f"Error initializing sound system: {e}")
        IS_PYGAME_AVAILABLE = False

def play_sound(sound_effect, loops=0):
    """
    Plays a sound effect if sounds are enabled.
    Only looping sounds are remembered for mute/unmute functionality.
    """
    global last_played_sound
    if not IS_PYGAME_AVAILABLE:
        return
        
    # If the sound is a one-shot (loops != -1), we don't want it to be the last remembered sound.
    # This prevents one-shot sounds like 'stop' or 'error' from re-playing on unmute.
    if loops != -1:
        last_played_sound = None
    else:
        last_played_sound = (sound_effect, loops)
    
    if is_sound_on and sound_effect:
        try:
            pygame.mixer.stop()
            sound_effect.play(loops=loops)
        except Exception as e:
            print(f"Error playing sound: {e}")

def stop_all_sounds():
    """Stops all currently playing sounds and forgets the last played sound."""
    global last_played_sound
    if IS_PYGAME_AVAILABLE:
        try:
            pygame.mixer.stop()
            last_played_sound = None
        except Exception as e:
            print(f"Error stopping sounds: {e}")

def toggle_sound():
    """Toggles the sound on and off and updates the button icon/text. Resumes sound on unmute."""
    global is_sound_on, last_played_sound
    if not IS_PYGAME_AVAILABLE:
        messagebox.showwarning("Sound Disabled", "The pygame library is not installed. Sound features are unavailable.")
        return

    is_sound_on = not is_sound_on
    
    # Update button appearance based on sound state
    sound_btn.config(text="Mute" if is_sound_on else "Unmute")

    if is_sound_on:
        # Unmuting: resume the last sound if there was one
        if last_played_sound:
            sound_effect, loops = last_played_sound
            if sound_effect:
                try:
                    sound_effect.play(loops=loops)
                except Exception as e:
                    print(f"Error resuming sound: {e}")
    else:
        # Muting: stop all sounds currently playing
        if IS_PYGAME_AVAILABLE:
            pygame.mixer.stop()

# --- Config Functions ---
def save_watermark_config(text):
    """Saves the watermark text to a config file."""
    try:
        with open("watermark_config.dll", "w", encoding='utf-8') as f:
            f.write(text)
    except Exception as e:
        print(f"Error saving watermark config: {e}")

def load_watermark_config():
    """Loads the watermark text from a config file."""
    default_text = "BG Dark Storage"
    try:
        if os.path.exists("watermark_config.dll"):
            with open("watermark_config.dll", "r", encoding='utf-8') as f:
                text = f.read().strip()
                return text if text else default_text
        return default_text
    except Exception as e:
        print(f"Error loading watermark config: {e}")
        return default_text

# --- New Helper Functions ---

def change_theme_color(color):
    """Changes the background color of the main UI elements."""
    # Determine colors based on the theme
    BG_COLOR = color
    FG_COLOR = "white" if color == "#364B61" else "black"
    SEPARATOR_COLOR = "#2c3e50" if color == "#364B61" else "#dddddd"
    
    # List of frames to update
    frames_to_update = [
        content_frame, input_frame, output_frame, watermark_frame,
        action_frame, progress_frame, input_entry_frame,
        output_entry_frame, watermark_entry_frame, footer_frame
    ]
    
    # List of labels to update
    labels_to_update = [
        input_frame.winfo_children()[0],
        output_frame.winfo_children()[0],
        watermark_frame.winfo_children()[0],
        progress_frame.winfo_children()[0],
        progress_frame.winfo_children()[2],
        footer_label
    ]
    
    # Apply background color to all frames
    for frame in frames_to_update:
        frame.config(bg=BG_COLOR)
        
    # Apply colors to all labels
    for label in labels_to_update:
        label.config(bg=BG_COLOR, fg=FG_COLOR)
        
    # Update separator
    separator.config(bg=SEPARATOR_COLOR)
    
    # Update status text widget background
    status_text_widget.config(bg=BG_COLOR, fg=FG_COLOR)
    tip_text_widget.config(bg=BG_COLOR, fg=FG_COLOR) # Update tip bar color
    
def get_progress_color(percentage):
    """
    Calculates a color from red through yellow to green based on a percentage.
    """
    percentage = max(0, min(100, percentage))
    
    if percentage <= 50:
        # Transition from Red (255, 0, 0) to Yellow (255, 255, 0)
        red = 255
        green = int(255 * (percentage / 50))
    else:
        # Transition from Yellow (255, 255, 0) to Green (0, 255, 0)
        red = int(255 * (1 - (percentage - 50) / 50))
        green = 255
        
    blue = 0
    
    return f"#{red:02x}{green:02x}{blue:02x}"

def truncate_filename(filename, length=40):
    """If a filename is longer than the given length, it truncates it and adds '...'."""
    if len(filename) > length:
        return filename[:length-3] + "..."
    return filename

def _open_location_in_thread(file_path):
    """
    This function runs in a separate thread.
    The task of opening File Explorer is done here.
    """
    try:
        if os.name == 'nt':  # Windows
            subprocess.Popen(['explorer', '/select,', os.path.normpath(file_path)])
        elif sys.platform == 'darwin':  # macOS
            subprocess.Popen(['open', '-R', file_path])
        else:  # Linux
            webbrowser.open(os.path.dirname(file_path))
    except Exception as e:
        print(f"Error opening file location: {e}")
        try:
            webbrowser.open(os.path.dirname(file_path))
        except Exception as e2:
            print(f"Error opening directory: {e2}")

def open_file_location(file_path):
    """
    Starts a new thread to open the given file path in the file explorer.
    This completely prevents the UI from blocking.
    """
    if file_path and os.path.exists(file_path):
        # Let's assign the task of opening the file explorer to a background thread
        thread = threading.Thread(target=_open_location_in_thread, args=(file_path,), daemon=True)
        thread.start()


def on_status_label_click(event):
    """When the status label is clicked, it opens the location of the relevant file."""
    global clickable_file_path
    if clickable_file_path:
        open_file_location(clickable_file_path)

def update_status(*text_tag_pairs, clickable_path=None):
    """
    Updates the status text widget with multiple text segments and styles.
    Accepts a variable number of (text, tag_name) tuples.
    """
    global clickable_file_path

    status_text_widget.config(state="normal")
    status_text_widget.delete("1.0", END)

    for text, tag in text_tag_pairs:
        if tag not in status_text_widget.tag_names():
            # A simple way to handle basic color names vs. complex tags
            if '#' in tag or tag in ['red', 'green', 'blue', 'cyan', 'orange', 'black', 'white']:
                status_text_widget.tag_configure(tag, foreground=tag)
            # For named styles like 'bold_white', they must be pre-configured
        status_text_widget.insert(END, text, tag)

    status_text_widget.tag_add("center_justify", "1.0", "end")
    status_text_widget.config(state="disabled")

    clickable_file_path = clickable_path
    if clickable_file_path:
        status_text_widget.config(cursor="hand2")
    else:
        status_text_widget.config(cursor="")

def cycle_tips():
    """Cycles through a list of tips and displays them in the tip bar."""
    global tip_index, tip_job, random_tips_shuffled
    
    welcome_tips = [
        "Supports only Screen recorded Videos & unofficial videos",
        "You can also reduce the size of large files"
    ]
    
    random_tips = [
        "Tip : You can Stop this Process any time",
        "Tip : You can Pause this Process any time",
        "Tip : Want to add more? Stop the current Process first",
        "Tip : Double-click on paths to edit Them.",
        "Tip : Click on the Change Button to edit Watermark.",
        [
            ("Tip : Click on a file name in the status bar to locate it ", "bold_black"),
            ("(It's take a long time)", "bold_white")
        ],
        "Tip : Use The 'Nomark' Button To Process Files Without Any Watermark.",
        "Tip : If a File Fails, It Will Be Skipped Automatically In The Next Process.",
        "Tip : For Silent Viewing, Press The Mute Button."
    ]

    if not random_tips_shuffled:
        random.shuffle(random_tips)
        random_tips_shuffled = True
    
    # Combine the lists for display
    all_tips = welcome_tips + random_tips

    tip_to_display = all_tips[tip_index]
    tip_text_widget.config(state="normal")
    tip_text_widget.delete("1.0", END)
    
    if isinstance(tip_to_display, list):
        for text, tag in tip_to_display:
            tip_text_widget.insert(END, text, tag)
    else: # It's a string
        tip_text_widget.insert(END, tip_to_display, "bold_black")
        
    tip_text_widget.tag_add("center_justify", "1.0", "end")
    tip_text_widget.config(state="disabled")
    
    tip_index = (tip_index + 1) % len(all_tips)
    
    tip_job = root.after(10000, cycle_tips) # Schedule next tip in 10 seconds


# --- Existing Functions ---

def reset_ui_state():
    """Resets the progress bar and status label to their initial state."""
    progress_bar['value'] = 0
    file_progress_bar['value'] = 0
    
    # Reset progress bar colors to red
    style.configure("OverallProgress.Horizontal.TProgressbar", background=get_progress_color(0))
    style.configure("FileProgress.Horizontal.TProgressbar", background=get_progress_color(0))
    
    update_status(("", "white"))

def validate_path(path_var, entry_widget):
    """Checks if a path is a valid directory and changes the appearance of the entry widget."""
    path = path_var.get().strip()
    if path and os.path.isdir(path):
        entry_widget.config(bg="#6df16d") #  green if valid
        return True
    else:
        entry_widget.config(bg="#f84444") #  red if invalid
        return False

# --- Path Entry Lock/Unlock Functions ---

def enable_path_entry(entry_widget):
    """
    Enables the entry widget upon double-clicking and sets up listeners to lock it.
    """
    if entry_widget['state'] == 'disabled':
        entry_widget.config(state='normal')
        entry_widget.focus_set()
        update_status(("Path can now be edited. Press Enter or click outside to save.", "cyan"))

        # Handler for the Return key press on the entry
        def _lock_on_return(event):
            lock_path_entry(event)

        # Handler for a global click anywhere else
        def _lock_on_global_click(event):
            exempt_widgets = [entry_widget]
            if entry_widget == input_entry:
                exempt_widgets.extend([btn_input, btn_show_input])
            elif entry_widget == output_entry:
                exempt_widgets.extend([btn_output, btn_show_output])

            if event.widget not in exempt_widgets:
                dummy_event = Event()
                dummy_event.widget = entry_widget
                dummy_event.keysym = '' # Not a key press
                lock_path_entry(dummy_event)

        # Bind the handlers
        entry_widget.bind('<Return>', _lock_on_return)
        root.bind('<Button-1>', _lock_on_global_click)

def lock_path_entry(event):
    """
    Locks the specified path entry widget, validates it, and cleans up listeners.
    """
    widget = event.widget
    if widget in [input_entry, output_entry] and widget['state'] == 'normal':
        # Validate the path
        if widget == input_entry:
            validate_path(input_folder, input_entry)
        elif widget == output_entry:
            validate_path(output_folder, output_entry)

        # Disable the widget again
        widget.config(state='disabled')
        update_show_buttons()
        check_and_update_start_button() # Check if start can be enabled
        
        # Clear the status message
        current_text = status_text_widget.get("1.0", "end-1c")
        if "Path can now be edited" in current_text:
            update_status(("", "white"))

        # Remove the listeners
        root.unbind('<Button-1>')
        widget.unbind('<Return>')

        # If Enter was pressed, focus the next appropriate control
        if event.keysym == 'Return':
            if widget == input_entry:
                output_entry.focus_set()
                enable_path_entry(output_entry)
            elif widget == output_entry:
                btn_start.focus()

def select_input_folder():
    """Opens a dialog box to select the input folder."""
    folder_selected = filedialog.askdirectory()
    if folder_selected:
        input_folder.set(folder_selected)
        validate_path(input_folder, input_entry)
        update_show_buttons()
        reset_ui_state()
        check_and_update_start_button()

def select_output_folder():
    """Opens a dialog box to select the output folder."""
    folder_selected = filedialog.askdirectory()
    if folder_selected:
        output_folder.set(folder_selected)
        validate_path(output_folder, output_entry)
        update_show_buttons()
        reset_ui_state()
        check_and_update_start_button()

def show_input_folder():
    """Opens the selected input folder in the file explorer."""
    path = input_folder.get()
    if path and os.path.isdir(path):
        try:
            webbrowser.open(path)
        except Exception as e:
            update_status((f"Error opening folder: {e}", "#8b0000"))

def show_output_folder():
    """Opens the selected output folder in the file explorer."""
    path = output_folder.get()
    if path and os.path.isdir(path):
        try:
            webbrowser.open(path)
        except Exception as e:
            update_status((f"Error opening folder: {e}", "#8b0000"))

def update_watermark_text(*args):
    """Limits the watermark text to 16 characters."""
    text = watermark_var.get()
    if len(text) > 16:
        watermark_var.set(text[:16])

# --- Watermark Function Updates ---

def disable_watermark_entry(event=None):
    """Disables the watermark entry field and resets the button."""
    if watermark_entry['state'] == 'normal':
        current_watermark = watermark_var.get().strip()
        if not current_watermark:
            current_watermark = "BG Dark Storage"
            watermark_var.set(current_watermark)
        
        save_watermark_config(current_watermark)
        
        watermark_entry.config(state="disabled")
        btn_change.config(text="Change", bg="#3D9CE1", command=browse_watermark_text)
        
        watermark_entry.unbind('<Return>')
        root.unbind('<Button-1>')
        
        reset_ui_state()
        update_status(("Watermark has been set.", "cyan"))
        root.after(2000, lambda: update_status(("", "white")))


def browse_watermark_text():
    """Enables the watermark entry field for editing and changes the button to 'Enter'."""
    btn_change.config(text="Enter", bg="#2ED474", command=disable_watermark_entry)

    watermark_entry.config(state="normal")
    watermark_entry.focus_set()
    watermark_entry.select_range(0, 'end')
    
    update_status(("You can now change the Watermark. Press Enter when done.", "cyan"))

    watermark_entry.bind('<Return>', disable_watermark_entry)
    root.bind('<Button-1>', lambda e: disable_watermark_entry() if e.widget not in [watermark_entry, btn_change] else None)


def without_watermark():
    """Removes the watermark text and disables the entry field."""
    watermark_var.set("")
    save_watermark_config("") # Save an empty watermark
    watermark_entry.config(state="disabled")
    watermark_entry.unbind('<Return>')
    root.unbind('<Button-1>')
    reset_ui_state()
    update_status(("Ready to process files without a watermark.", "cyan"))
    root.after(2000, lambda: update_status(("", "white")))

def update_show_buttons(*args):
    """Enables/disables the 'Show Folder' buttons based on path validity."""
    btn_show_input.config(state="normal" if validate_path(input_folder, input_entry) else "disabled")
    btn_show_output.config(state="normal" if validate_path(output_folder, output_entry) else "disabled")

def set_ui_processing_state(is_processing):
    """Disables/enables UI controls when a process is running."""
    btn_state = "disabled" if is_processing else "normal"
    # Remove btn_start from this loop to control it independently
    for btn in [btn_input, btn_output, btn_change, btn_without]:
        btn.config(state=btn_state)

    if is_processing:
        btn_start.config(state="disabled") # Manually disable on process start
    else:
        # On process end, re-check conditions to see if it should be enabled
        # This will also restart the live monitoring.
        check_and_update_start_button()

    input_entry.config(state="disabled")
    output_entry.config(state="disabled")

    if is_processing:
        input_entry.unbind('<Double-1>')
        output_entry.unbind('<Double-1>')
    else:
        input_entry.bind('<Double-1>', lambda e: enable_path_entry(input_entry))
        output_entry.bind('<Double-1>', lambda e: enable_path_entry(output_entry))
        change_theme_color("#364B61") # Revert theme to grey when processing ends

    btn_stop.config(state="normal" if is_processing else "disabled")
    btn_pause_resume.config(state="normal" if is_processing else "disabled")
    
    update_show_buttons()

def reset_all():
    """Resets the entire application to its initial state."""
    if messagebox.askyesno("Reset All", "This will reset all paths and clear the error history for this session. Are you sure?"):
        stop_monitoring_event.set()
        stop_all_sounds() # This will now also clear last_played_sound
        if current_process:
            stop_event.set()
            pause_event.set()
        input_folder.set("")
        output_folder.set("")
        watermark_var.set(load_watermark_config())
        
        input_entry.config(state="disabled", bg='white')
        output_entry.config(state="disabled", bg='white')
        watermark_entry.config(state="disabled")

        change_theme_color("#364B61")
        reset_ui_state()
        
        # Clear in-memory error log
        error_files.clear()

        update_status(("Reset completed.", "cyan"))
        btn_start.config(state="disabled") # Explicitly disable start button on reset
        root.after(2000, lambda: update_status(("", "white")))
        update_show_buttons()
        stop_event.clear()

def validate_all_paths():
    """Checks if both input and output paths are valid before starting."""
    is_valid = validate_path(input_folder, input_entry) and validate_path(output_folder, output_entry)
    if not is_valid:
        play_sound(error_sound, loops=0)
    return is_valid

def toggle_pause_resume():
    """Toggles the process between Pause and Resume."""
    if pause_event.is_set():
        # PAUSING
        pause_event.clear()
        btn_pause_resume.config(text="Resume")
        update_status(("Process paused. Press Resume to continue.", "cyan"))
        play_sound(pause_sound, loops=-1)
        messagebox.showinfo("Pause", "Current file is processing...\n\n All other files will automatically pause until it finishes.")
    else:
        # RESUMING
        stop_all_sounds() # This correctly stops the pause sound and clears it from memory.
        pause_event.set()
        btn_pause_resume.config(text="Pause")
        update_status(("Process resuming...", "cyan"))

def toggle_skip_error():
    """Toggles the auto_skip_errors flag and updates the button text and color."""
    global auto_skip_errors
    auto_skip_errors = not auto_skip_errors
    
    if auto_skip_errors:
        btn_skip_error.config(text="Keep Error", bg="#5DADE2") # Light Blue
    else:
        btn_skip_error.config(text="Skip Error", bg="#F39C12") # Orange
    
def stop_processing():
    """Stops the currently running process and the FFmpeg subprocess, and removes any partially created file."""
    if messagebox.askokcancel("Stop Process", "Are you sure you want to stop the current process?"):
        global current_process
        stop_event.set()
        play_sound(stop_sound, loops=0) # Plays the stop sound ONCE and clears last_played_sound.
        
        if not pause_event.is_set():
            pause_event.set()

        if not (current_process and current_process.poll() is None):
            set_ui_processing_state(False)
            return

        file_to_open_on_click = getattr(current_process, 'last_input_file', None)
        file_to_delete = getattr(current_process, 'last_output_file', None)

        try:
            print("Terminating FFmpeg process...")
            current_process.terminate()
            current_process.wait(timeout=2)
            print("Process terminated.")
        except subprocess.TimeoutExpired:
            print("Process did not terminate in time, forcing kill.")
            current_process.kill()
            current_process.wait()
        except Exception as e:
            print(f"Error during process termination: {e}")

        file_deleted = False
        if file_to_delete:
            for attempt in range(3):
                if os.path.exists(file_to_delete):
                    try:
                        print(f"Attempting to remove partial file: {file_to_delete}")
                        os.remove(file_to_delete)
                        print("File removed successfully.")
                        
                        short_name = truncate_filename(os.path.basename(file_to_delete))
                        update_status(
                            ("Removed partially created file: ", "orange"),
                            (short_name, "filename_style"),
                            clickable_path=file_to_open_on_click
                        )
                        
                        file_deleted = True
                        break
                    except PermissionError:
                        print(f"PermissionError on attempt {attempt + 1}. Retrying...")
                        time.sleep(0.5)
                    except Exception as e:
                        print(f"Error removing partial file: {e}")
                        break
                else:
                    break

        if not file_deleted:
            update_status(("Process stopped by user.", "orange"))

        set_ui_processing_state(False)
        current_process = None
        # No need for stop_all_sounds() here, as play_sound already cleared the last sound.

# --- Start Button Live Update ---
# The following function continuously monitors the input folder.
# It automatically enables or disables the "Start Process" button
# based on whether media files are present.
# This updates instantly when files are added or removed.
def monitor_input_folder_thread(input_path):
    """Monitors the input folder for file changes in a background thread."""
    last_found_state = None

    while not stop_monitoring_event.is_set():
        try:
            if not os.path.isdir(input_path):
                raise FileNotFoundError("Input directory no longer exists.")

            found_media_file = False
            for _, _, files in os.walk(input_path):
                if stop_monitoring_event.is_set(): break
                for file in files:
                    if file.lower().endswith(('.mp4', '.mkv', '.avi', '.mov', '.flv', '.webm', '.jpg', '.jpeg', '.png', '.bmp', '.webp')):
                        found_media_file = True
                        break
                if found_media_file:
                    break
            
            if found_media_file != last_found_state:
                last_found_state = found_media_file
                if found_media_file:
                    root.after(0, lambda: btn_start.config(state="normal"))
                    root.after(0, lambda: update_status(("Ready to process.", "cyan")))
                else:
                    root.after(0, lambda: btn_start.config(state="disabled"))
                    root.after(0, lambda: update_status(("No media files found in the input folder.", "orange")))

        except Exception as e:
            print(f"Error during file monitoring: {e}")
            root.after(0, lambda: btn_start.config(state="disabled"))
            break
        
        time.sleep(2)

def check_and_update_start_button():
    """Validates paths and starts/stops the live file monitoring thread."""
    global monitoring_thread
    
    stop_monitoring_event.set()

    is_input_valid = validate_path(input_folder, input_entry)
    is_output_valid = validate_path(output_folder, output_entry)

    if is_input_valid and is_output_valid:
        btn_start.config(state="disabled")
        update_status(("Scanning for media files...", "cyan"))
        
        stop_monitoring_event.clear()
        input_path = input_folder.get()
        monitoring_thread = threading.Thread(target=monitor_input_folder_thread, args=(input_path,), daemon=True)
        monitoring_thread.start()
    else:
        btn_start.config(state="disabled")

def start_processing_thread():
    """Validates paths and starts the file processing in a new thread."""
    stop_monitoring_event.set() # Stop live monitoring before processing
    global auto_skip_errors
    
    if messagebox.askyesno("BG Watermarker PRO", "Do you want to KEEP ERRORS?\n\n(Click 'YES' to KEEP ERRORS Or Click 'NO' to Skip ERRORS.)"):
        if auto_skip_errors:
            toggle_skip_error()
    else:
        if not auto_skip_errors:
            toggle_skip_error()

    stop_all_sounds()
    if not validate_all_paths():
        messagebox.showerror("Invalid Paths", "Please provide valid input and output folders.")
        check_and_update_start_button() # Restart monitoring if start fails
        return

    stop_event.clear()
    pause_event.set()
    btn_pause_resume.config(text="Pause")
    set_ui_processing_state(True)
    threading.Thread(target=_process_files, daemon=True).start()


def _process_files():
    """The main file processing logic that runs in a background thread."""
    global current_process

    input_path = input_folder.get()
    output_path = output_folder.get()
    watermark_text = watermark_var.get().strip()

    start_time = time.time()
    start_datetime_str = datetime.now().strftime('%Y-%m-%d_%I-%M-%S-%p')

    try:
        file_list = [
            os.path.join(root_dir, file)
            for root_dir, _, files in os.walk(input_path)
            for file in files
            if file.lower().endswith(('.mp4', '.mkv', '.avi', '.mov', '.flv', '.webm', '.jpg', '.jpeg', '.png', '.bmp', '.webp'))
        ]
    except Exception as e:
        play_sound(error_sound, loops=-1)
        root.after(0, lambda: messagebox.showerror("Error", f"Error reading input folder: {e}"))
        root.after(0, lambda: set_ui_processing_state(False))
        return

    if not file_list:
        play_sound(error_sound, loops=-1)
        root.after(0, lambda: update_status(("No valid media files found for processing.", "red")))
        root.after(0, lambda: set_ui_processing_state(False))
        return

    # Initial scan to separate files
    files_to_process = []
    skipped_files_at_start = []
    skipped_due_to_error = []
    for file_path in file_list:
        if file_path in error_files:
            skipped_due_to_error.append(file_path)
        else:
            rel_path = os.path.relpath(os.path.dirname(file_path), input_path)
            out_dir = os.path.join(output_path, rel_path)
            out_file = os.path.join(out_dir, os.path.basename(file_path))
            if os.path.exists(out_file):
                skipped_files_at_start.append(file_path)
            else:
                files_to_process.append(file_path)

    total_files = len(file_list)
    skipped_count = len(skipped_files_at_start)
    skipped_error_count = len(skipped_due_to_error)
    
    processing_details = [f"**SKIPPED (Already Exists)**: {fp}\n\n" for fp in skipped_files_at_start]
    processing_details.extend([f"**SKIPPED (Previous Error)**: {fp}\n\n" for fp in skipped_due_to_error])


    # Update UI with initial skipped progress
    if total_files > 0:
        initial_skipped = skipped_count + skipped_error_count
        initial_progress = (initial_skipped / total_files) * 100
        initial_color = get_progress_color(initial_progress)
        def update_initial_progress():
            progress_bar.config(value=initial_progress)
            style.configure("OverallProgress.Horizontal.TProgressbar", background=initial_color)
            if initial_skipped > 0:
                update_status((f"Skipped {initial_skipped} files (existing or previous errors).", "orange"))
                time.sleep(1.5)
        root.after(0, update_initial_progress)

    if not files_to_process:
        root.after(0, lambda: update_status(
            ("All ", "bold_black_status"),
            (f"{total_files}", "bold_dark_yellow"),
            (" files already processed or have errors.", "bold_black_status")
        ))
        root.after(0, lambda: set_ui_processing_state(False))
        return

    processed_count_in_loop = 0
    error_count = 0
    current_file_offset = skipped_count + skipped_error_count

    for index, file_path in enumerate(files_to_process, 1):
        pause_event.wait()
        if stop_event.is_set():
            break
        
        root.after(0, lambda: change_theme_color("#DB7093"))
        
        root.after(0, lambda: file_progress_bar.config(value=0))
        root.after(0, lambda: style.configure("FileProgress.Horizontal.TProgressbar", background=get_progress_color(0)))
        
        short_name = truncate_filename(os.path.basename(file_path))
        
        rel_path = os.path.relpath(os.path.dirname(file_path), input_path)
        out_dir = os.path.join(output_path, rel_path)
        os.makedirs(out_dir, exist_ok=True)
        out_file = os.path.join(out_dir, os.path.basename(file_path))

        prefix = f"[{current_file_offset + index}/{total_files}] Preparing: "
        root.after(0, lambda p=prefix, s=short_name, path=file_path: update_status((p, "#A9A9A9"), (s, "filename_style"), clickable_path=path))

        try:
            prefix = f"[{current_file_offset + index}/{total_files}] Processing: "
            root.after(0, lambda p=prefix, s=short_name, path=file_path: update_status((p, "bold_black"), (s, "filename_style"), clickable_path=path))

            if file_path.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.webp')):
                process_image(file_path, out_file, watermark_text)
                color = get_progress_color(100)
                root.after(0, lambda c=color: (
                    file_progress_bar.config(value=100),
                    style.configure("FileProgress.Horizontal.TProgressbar", background=c)
                ))
            else:
                process_video(file_path, out_file, watermark_text, index, total_files, current_file_offset)
                if not stop_event.is_set():
                    color = get_progress_color(100)
                    root.after(0, lambda c=color: (
                        file_progress_bar.config(value=100),
                        style.configure("FileProgress.Horizontal.TProgressbar", background=c)
                    ))

            if not stop_event.is_set():
                processed_count_in_loop += 1
                processing_details.append(f"**SUCCESS**: {file_path} -> {out_file}\n\n")
                prefix = f"[{current_file_offset + index}/{total_files}] ✔️ Success: "
                root.after(0, lambda p=prefix, s=short_name, path=out_file: update_status((p, "green"), (s, "filename_style"), clickable_path=path))

        except Exception as e:
            error_count += 1
            add_error_file(file_path) # Add file to error log
            error_str = str(e)
            # Check if it's an FFmpeg error to provide a better message
            if "FFmpeg error" in error_str:
                error_msg = f"**ERROR** on {file_path}: FFmpeg failed. Reason: Corrupted Video or unsupported format.\n\n"
            else:
                error_msg = f"**ERROR** on {file_path}: {error_str}\n\n"
            
            print(error_msg)
            processing_details.append(error_msg)
            
            if auto_skip_errors:
                # Auto-skip mode is on, play sound once, log, and continue
                play_sound(error_sound, loops=0)
                prefix = f"[{current_file_offset + index}/{total_files}] ⏩ Skipped Error: "
                root.after(0, lambda p=prefix, s=short_name, path=file_path: update_status((p, "orange"), (s, "filename_style"), clickable_path=path))
                time.sleep(1) # Brief pause to make the status visible
            else:
                # Keep Error mode: pause and show dialog
                play_sound(error_sound, loops=-1)
                prefix = f"[{current_file_offset + index}/{total_files}] ❌ Error: "
                
                # Update status label first
                root.after(0, lambda p=prefix, s=short_name, path=file_path: update_status((p, "red"), (s, "filename_style"), clickable_path=path))
                
                def handle_error_on_main_thread(err_file_path, err_file_basename):
                    if pause_event.is_set():
                        pause_event.clear()
                        btn_pause_resume.config(text="Resume")
                    
                    if messagebox.askyesno(
                        "Error Found", 
                        f"An error occurred while processing:\n\n{err_file_basename}\n\nDo you want to open the file's location?"
                    ):
                        open_file_location(err_file_path)

                root.after(0, lambda fp=file_path, bn=os.path.basename(file_path): handle_error_on_main_thread(fp, bn))

        if not stop_event.is_set():
            new_progress = ((current_file_offset + index) / total_files) * 100
            progress_color = get_progress_color(new_progress)
            root.after(0, lambda prog=new_progress, color=progress_color: (
                progress_bar.config(value=prog),
                style.configure("OverallProgress.Horizontal.TProgressbar", background=color)
            ))

    if not stop_event.is_set():
        stop_all_sounds() 
        log_dir = os.path.join(output_path, "_processing_logs")
        os.makedirs(log_dir, exist_ok=True)
        log_file_path = os.path.join(log_dir, f"log_{start_datetime_str}.txt")

        end_time = time.time()
        elapsed_seconds = end_time - start_time
        elapsed_h = int(elapsed_seconds // 3600)
        elapsed_m = int((elapsed_seconds % 3600) // 60)
        elapsed_s = int(elapsed_seconds % 60)

        summary = (
            f"Processing Log - {datetime.now().strftime('%Y-%m-%d %I:%M:%S %p')}\n"
            f"--------------------------------------------------\n"
            f"Input Folder: {input_path}\n"
            f"Output Folder: {output_path}\n"
            f"Watermark: '{watermark_text}'\n\n"
            f"Elapsed Time: {elapsed_h}h {elapsed_m}m {elapsed_s}s\n"
            f"Total Files: {total_files}\n"
            f"Successfully Processed: {processed_count_in_loop}\n"
            f"Skipped (Already Exists): {skipped_count}\n"
            f"Skipped (Previous Error): {skipped_error_count}\n"
            f"Errors This Session: {error_count}\n"
            f"--------------------------------------------------\n\n"
            + "".join(processing_details)
        )
        with open(log_file_path, "w", encoding='utf-8') as log_f:
            log_f.write(summary)

        final_status = f"Process complete! Processed: {processed_count_in_loop}, Skipped: {skipped_count + skipped_error_count}, Errors: {error_count}"
        
        root.after(0, lambda: update_status(("Process completed. Enjoy!", "bold_white")))
        
        if messagebox.askyesno("Process Complete", f"{final_status}\n\nA log file was created. Do you want to open it?"):
            webbrowser.open(log_file_path)

    # Manually re-enable UI without restarting the monitoring thread to preserve the final message.
    def finalize_ui_after_completion():
        btn_state = "normal"
        for btn in [btn_input, btn_output, btn_change, btn_without]:
            btn.config(state=btn_state)

        # Re-enable start button if files still exist
        if validate_path(input_folder, input_entry) and validate_path(output_folder, output_entry):
            # A quick check for files is still needed to decide if start should be enabled.
            # This won't run continuously, just once.
            has_files = False
            try:
                for _, _, files in os.walk(input_folder.get()):
                    for file in files:
                        if file.lower().endswith(('.mp4', '.mkv', '.avi', '.mov', '.flv', '.webm', '.jpg', '.jpeg', '.png', '.bmp', '.webp')):
                            has_files = True
                            break
                    if has_files:
                        break
            except Exception:
                has_files = False # Default to disabled on error
            
            if has_files:
                btn_start.config(state="normal")
            else:
                btn_start.config(state="disabled")
        else:
            btn_start.config(state="disabled")

        input_entry.config(state="disabled")
        output_entry.config(state="disabled")
        input_entry.bind('<Double-1>', lambda e: enable_path_entry(input_entry))
        output_entry.bind('<Double-1>', lambda e: enable_path_entry(output_entry))
        change_theme_color("#364B61")

        btn_stop.config(state="disabled")
        btn_pause_resume.config(state="disabled")
        update_show_buttons()

    root.after(0, finalize_ui_after_completion)


def process_image(input_file, output_file, text):
    """Adds a watermark to an image and saves it."""
    try:
        with Image.open(input_file) as img:
            img = img.convert('RGBA')
            if text:
                watermark_layer = Image.new('RGBA', img.size, (255, 255, 255, 0))
                draw = ImageDraw.Draw(watermark_layer)

                font_size = max(12, int(img.height * 0.03))
                try:
                    font = ImageFont.truetype("arial.ttf", font_size)
                except IOError:
                    font = ImageFont.load_default()

                bbox = draw.textbbox((0, 0), text, font=font)
                text_width = bbox[2] - bbox[0]
                text_height = bbox[3] - bbox[1]

                margin = int(font_size * 0.5)
                x = img.width - text_width - margin
                y = img.height - text_height - margin

                draw.rectangle((x - 5, y - 5, x + text_width + 5, y + text_height + 5), fill=(0, 0, 0, 128))
                draw.text((x, y), text, font=font, fill=(255, 255, 255, 220))

                img = Image.alpha_composite(img, watermark_layer)

            img.convert('RGB').save(output_file, quality=90, optimize=True)
    except Exception as e:
        if os.path.exists(output_file): os.remove(output_file)
        raise Exception(f"Error processing image: {e}")

def time_str_to_seconds(time_str):
    """Converts HH:MM:SS.ms time string to seconds."""
    try:
        h, m, s_ms = time_str.split(':')
        s, ms = (s_ms.split('.') + ['0'])[:2]
        return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0
    except Exception:
        return 0.0

def process_video(input_file, output_file, text, index, total_files, skipped_count):
    """Compresses a video and adds a watermark using FFmpeg."""
    global current_process
    if stop_event.is_set(): return

    try:
        ffmpeg_path = resource_path(os.path.join("ffmpeg", "ffmpeg.exe" if os.name == 'nt' else "ffmpeg"))
        ffprobe_path = resource_path(os.path.join("ffmpeg", "ffprobe.exe" if os.name == 'nt' else "ffprobe"))

        if not os.path.exists(ffmpeg_path) or not os.path.exists(ffprobe_path):
            raise FileNotFoundError(f"ffmpeg/ffprobe not found in the 'ffmpeg' folder! Path: {ffmpeg_path}")

        startupinfo = None
        if os.name == 'nt':
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

        cmd_duration = [ffprobe_path, '-v', 'error', '-show_entries', 'format=duration',
                        '-of', 'default=noprint_wrappers=1:nokey=1', input_file]
        duration_result = subprocess.run(cmd_duration, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, startupinfo=startupinfo)
        total_duration = 0
        try:
            total_duration = float(duration_result.stdout.strip())
        except ValueError:
            print(f"Warning: Could not determine duration for {os.path.basename(input_file)}")

        cmd_probe = [ffprobe_path, '-v', 'error', '-select_streams', 'v:0',
                     '-show_entries', 'stream=width,height', '-of', 'csv=p=0', input_file]
        result = subprocess.run(cmd_probe, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, startupinfo=startupinfo)
        
        # Check for ffprobe errors or empty output before trying to parse dimensions
        if result.returncode != 0 or not result.stdout.strip():
            error_message = result.stderr.strip() if result.stderr.strip() else "Could not read video metadata (is it a valid video file?)"
            raise Exception(f"FFprobe error: {error_message}")

        try:
            width, height = map(int, result.stdout.strip().split(','))
        except ValueError:
            # This will catch the "invalid literal for int()" error if the output is not as expected
            raise Exception(f"FFprobe error: Unexpected format for video dimensions '{result.stdout.strip()}'")

        font_size = max(12, int(height * 0.03))
        margin = int(height * 0.02)

        command = [ffmpeg_path, '-i', input_file]
        if text:
            vf_filter = f"drawtext=text='{text}':fontcolor=white:fontsize={font_size}:box=1:boxcolor=black@0.5:boxborderw=5:x=w-tw-{margin}:y=h-th-{margin}"
            command.extend(['-vf', vf_filter])

        command.extend(['-c:v', 'libx264', '-preset', 'slow', '-crf', '23',
                        '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart',
                        '-y', output_file])

        current_process = subprocess.Popen(command, startupinfo=startupinfo, stderr=subprocess.PIPE, universal_newlines=True, encoding='utf-8')
        
        current_process.last_output_file = output_file
        current_process.last_input_file = input_file

        stderr_lines = []
        for line in current_process.stderr:
            stderr_lines.append(line)
            if stop_event.is_set(): 
                break

            if total_duration > 0 and 'time=' in line and 'bitrate=' in line:
                try:
                    time_str = line.split('time=')[1].split(' ')[0]
                    current_time = time_str_to_seconds(time_str)
                    progress_percent = (current_time / total_duration) * 100
                    
                    prefix = f"[{skipped_count + index}/{total_files}] Processing: "
                    short_name = truncate_filename(os.path.basename(input_file))
                    suffix = f" [{int(progress_percent)}%]"
                    
                    progress_color = get_progress_color(progress_percent)
                    
                    root.after(0, 
                        lambda p=prefix, s=short_name, sfx=suffix, prog=progress_percent, path=input_file, s_color=progress_color: (
                            file_progress_bar.config(value=prog), 
                            style.configure("FileProgress.Horizontal.TProgressbar", background=s_color),
                            update_status((p, "bold_black"), (s, "filename_style"), (sfx, "bold_black"), clickable_path=path)
                        ))
                except Exception as e:
                    print(f"Progress parsing error: {e}")

        current_process.wait()

        if current_process.returncode != 0 and not stop_event.is_set():
            full_stderr = "".join(stderr_lines)
            raise Exception(f"FFmpeg error: {full_stderr.strip()}")

    except Exception as e:
        if stop_event.is_set():
            print(f"Ignoring exception during stop sequence: {e}")
            return

        if 'output_file' in locals() and os.path.exists(output_file):
            try:
                os.remove(output_file)
            except Exception as remove_e:
                print(f"Could not remove partial file {output_file}: {remove_e}")
        raise e
    finally:
        if not stop_event.is_set():
            current_process = None


def animate_to_center(win):
    """Animates the window to the center of the screen."""
    win.update_idletasks()
    width = win.winfo_width()
    height = win.winfo_height()
    screen_width = win.winfo_screenwidth()
    screen_height = win.winfo_screenheight()
    x = (screen_width // 2) - (width // 2)
    y = (screen_height // 2) - (height // 2) - 40
    win.geometry(f'{width}x{height}+{x}+{y}')

def on_closing():
    """Runs when the window is being closed."""
    stop_monitoring_event.set()
    if tip_job:
        root.after_cancel(tip_job)
    if current_process and messagebox.askyesno("Exit", "A process is currently running. Do you want to exit?"):
        stop_processing()
        if IS_PYGAME_AVAILABLE:
            pygame.quit()
        root.destroy()
    elif not current_process:
        if IS_PYGAME_AVAILABLE:
            pygame.quit()
        root.destroy()

# --- UI Setup ---
root = Tk()
root.withdraw() # Hide window initially to prevent animation flicker
root.title("BG Watermarker PRO V4.09")

# --- Set Window Icon using Pillow ---
try:
    # Assumes an 'icon.ico' file exists in the same directory or resource path
    icon_path = resource_path("icon.ico") 
    icon_image_pil = Image.open(icon_path)
    icon_image_tk = ImageTk.PhotoImage(icon_image_pil)
    root.iconphoto(False, icon_image_tk)
except Exception as e:
    print(f"Warning: Could not load window icon. Make sure 'icon.ico' is in the correct folder. Error: {e}")


root.geometry("644x644") 
root.resizable(False, False)
root.protocol("WM_DELETE_WINDOW", on_closing)

# --- Initialize Sound System ---
initialize_sound()
# No longer loading from a file, the error set starts empty.


# Style object for themed widgets like the progress bar
style = ttk.Style(root)
style.theme_use('clam')  # A theme that allows coloring the progress bar

# Configure the custom style for the file progress bar
style.configure("FileProgress.Horizontal.TProgressbar",
                troughcolor='#e0e0e0',
                bordercolor='#c0c0c0',
                background=get_progress_color(0)) # Initial color is red

# Configure the custom style for the overall progress bar
style.configure("OverallProgress.Horizontal.TProgressbar",
                troughcolor='#e0e0e0',
                bordercolor='#c0c0c0',
                background=get_progress_color(0)) # Initial color is red


custom_font = tkfont.Font(family="Segoe UI", size=11)
bold_font = tkfont.Font(family="Segoe UI", size=11, weight="bold")

# --- Main Canvas for Background Image ---
canvas = Canvas(root, width=644, height=644, bd=0, highlightthickness=0)
canvas.pack(fill="both", expand=True)

try:
    # --- Image Loading ---
    bg_image_path = resource_path("background.jpg")
    header_image_path = resource_path("header_bg.jpg")

    bg_image_pil = Image.open(bg_image_path).resize((644, 644), Image.Resampling.LANCZOS)
    bg_image_tk = ImageTk.PhotoImage(bg_image_pil)
    canvas.create_image(0, 0, image=bg_image_tk, anchor="nw")

    header_img_pil = Image.open(header_image_path).resize((645, 55))
    header_img_tk = ImageTk.PhotoImage(header_img_pil)
    canvas.create_image(0, 0, image=header_img_tk, anchor="nw")
    
except FileNotFoundError as e:
    print(f"Warning: Image not found - {e}. Using colors only.")
    canvas.config(bg="#364B61") # Initial grey background
except Exception as e:
    print(f"Error loading images: {e}")


# --- Content Frame ---
content_frame = Frame(canvas, padx=20, pady=10, bg="#364B61")
canvas.create_window(322, 325, window=content_frame, anchor="center", width=607, height=540)


BG_COLOR = "#364B61"
FG_COLOR = "white"
LBL_STYLE = {"bg": BG_COLOR, "fg": FG_COLOR, "font": bold_font}
BTN_STYLE_BLUE = {"bg": "#3498db", "fg": "white", "font": custom_font, "width": 10}
BTN_STYLE_PURPLE = {"bg": "#8e44ad", "fg": "white", "font": custom_font, "width": 10}
DISABLED_STYLE = {"disabledbackground": "#cccccc", "disabledforeground": "#666666"}


input_frame = Frame(content_frame, bg=BG_COLOR)
input_frame.pack(fill="x", pady=5, anchor="n")
Label(input_frame, text="Input Folder:", **LBL_STYLE).pack(anchor="w")
input_entry_frame = Frame(input_frame, bg=BG_COLOR)
input_entry_frame.pack(fill="x")
input_folder = StringVar()
input_entry = Entry(input_entry_frame, textvariable=input_folder, font=custom_font, width=40, state="disabled", disabledbackground="#eeeeee", disabledforeground="black")
input_entry.pack(side="left", fill="x", expand=True, ipady=4)
btn_input = Button(input_entry_frame, text="Browse", command=select_input_folder, **BTN_STYLE_BLUE)
btn_input.pack(side="left", padx=5)
btn_show_input = Button(input_entry_frame, text="Show", command=show_input_folder, **BTN_STYLE_PURPLE, state="disabled")
btn_show_input.pack(side="left")

output_frame = Frame(content_frame, bg=BG_COLOR)
output_frame.pack(fill="x", pady=5, anchor="n")
Label(output_frame, text="Output Folder:", **LBL_STYLE).pack(anchor="w")
output_entry_frame = Frame(output_frame, bg=BG_COLOR)
output_entry_frame.pack(fill="x")
output_folder = StringVar()
output_entry = Entry(output_entry_frame, textvariable=output_folder, font=custom_font, width=40, state="disabled", disabledbackground="#eeeeee", disabledforeground="black")
output_entry.pack(side="left", fill="x", expand=True, ipady=4)
btn_output = Button(output_entry_frame, text="Browse", command=select_output_folder, **BTN_STYLE_BLUE)
btn_output.pack(side="left", padx=5)
btn_show_output = Button(output_entry_frame, text="Show", command=show_output_folder, **BTN_STYLE_PURPLE, state="disabled")
btn_show_output.pack(side="left")

watermark_frame = Frame(content_frame, bg=BG_COLOR)
watermark_frame.pack(fill="x", pady=10, anchor="n")
Label(watermark_frame, text="Watermark Text (Max 16 characters):", **LBL_STYLE).pack(anchor="w")
watermark_entry_frame = Frame(watermark_frame, bg=BG_COLOR)
watermark_entry_frame.pack(fill="x")
watermark_var = StringVar(value=load_watermark_config()) # Load the saved watermark
watermark_var.trace_add("write", update_watermark_text)
watermark_entry = Entry(watermark_entry_frame, textvariable=watermark_var, font=custom_font, width=40, state="disabled", disabledbackground="#eeeeee", disabledforeground="black")
watermark_entry.pack(side="left", fill="x", expand=True, ipady=4)
btn_change = Button(watermark_entry_frame, text="Change", command=browse_watermark_text, bg="#2980b9", fg="white", font=custom_font, width=10)
btn_change.pack(side="left", padx=5)
btn_without = Button(watermark_entry_frame, text=" Nomark", command=without_watermark, bg="#00ffdd", fg="black", font=custom_font, width=10)
btn_without.pack(side="left")

separator = Frame(content_frame, height=2, bg="#e0e0e0")
separator.pack(fill="x", pady=10)

# --- Action Frame (Button Section) - Buttons have been rearranged ---
action_frame = Frame(content_frame, bg=BG_COLOR)
action_frame.pack(fill="x", pady=10)

btn_start = Button(action_frame, text="Start Process", command=start_processing_thread, font=bold_font, bg="#27ae60", fg="white", width=12, height=2, state="disabled")
btn_start.pack(side="left", padx=(0, 5))

btn_pause_resume = Button(action_frame, text="Pause", command=toggle_pause_resume, font=bold_font, bg="#f39c12", fg="white", width=12, height=2, state="disabled")
btn_pause_resume.pack(side="left", padx=5)

btn_stop = Button(action_frame, text="Stop", command=stop_processing, font=bold_font, bg="#e74c3c", fg="white", width=12, height=2, state="disabled")
btn_stop.pack(side="left", padx=5)

# Sound Button (Moved and restyled)
sound_btn = Button(action_frame, text="Mute", command=toggle_sound, font=bold_font, bg="#1abc9c", fg="white", width=12, height=2)
sound_btn.pack(side="left", padx=5)


# --- HIDDEN BUTTONS ---
# These buttons are created but not displayed on the UI by calling .pack()
btn_skip_error = Button(action_frame, text="Skip Error", command=toggle_skip_error, font=bold_font, bg="#F39C12", fg="white", width=12, height=2)
btn_reset = Button(action_frame, text="Reset All", command=reset_all, font=bold_font, bg="#c0392b", fg="white", width=12, height=2)


# --- Progress Frame (Progress Display Section) - Position has been changed ---
progress_frame = Frame(content_frame, bg=BG_COLOR)
progress_frame.pack(fill="x", pady=5)

# Current File Progress (Now first)
Label(progress_frame, text="Current File Progress:", **LBL_STYLE).pack()
# Apply the custom style to the progress bar
file_progress_bar = ttk.Progressbar(progress_frame, length=400, mode="determinate", style="FileProgress.Horizontal.TProgressbar")
file_progress_bar.pack(pady=(0, 10))

# Overall Progress (Now second)
Label(progress_frame, text="Overall Progress:", **LBL_STYLE).pack()
# Apply the custom style to the progress bar
progress_bar = ttk.Progressbar(progress_frame, length=550, mode="determinate", style="OverallProgress.Horizontal.TProgressbar")
progress_bar.pack()

# --- Status Text Widget (For colored text) ---
status_text_widget = Text(content_frame, font=custom_font, bg=BG_COLOR, fg=FG_COLOR, height=2, wrap="word", bd=0, highlightthickness=0)
status_text_widget.pack(fill="x", pady=5)
status_text_widget.bind("<Button-1>", on_status_label_click)

# --- Tip Text Widget ---
tip_text_widget = Text(content_frame, font=bold_font, bg=BG_COLOR, fg=FG_COLOR, height=1, wrap="word", bd=0, highlightthickness=0)
tip_text_widget.pack(fill="x", pady=(0, 5))

# Configure tags for colors
status_text_widget.tag_configure("black", foreground="black")
status_text_widget.tag_configure("bold_black", foreground="black", font=bold_font)
status_text_widget.tag_configure("bold_black_status", foreground="black", font=bold_font)
status_text_widget.tag_configure("bold_dark_yellow", foreground="#FFBF00", font=bold_font)
status_text_widget.tag_configure("white", foreground="white") 
status_text_widget.tag_configure("bold_white", foreground="white", font=bold_font)
status_text_widget.tag_configure("blue", foreground="blue")
status_text_widget.tag_configure("cyan", foreground="cyan")
status_text_widget.tag_configure("dark_blue", foreground="blue")
status_text_widget.tag_configure("#8b0000", foreground="#8b0000") # Dark Red
status_text_widget.tag_configure("orange", foreground="orange")
status_text_widget.tag_configure("#A9A9A9", foreground="#A9A9A9") # Dark Gray
status_text_widget.tag_configure("#5DADE2", foreground="#5DADE2") # Light Blue
status_text_widget.tag_configure("#2ECC71", foreground="#2ECC71") # Green
status_text_widget.tag_configure("red", foreground="red")
status_text_widget.tag_configure("green", foreground="green")
status_text_widget.tag_configure("#00FF00", foreground="#008000") # Darker Green
status_text_widget.tag_configure("filename_style", foreground="cyan", font=bold_font) 
status_text_widget.tag_configure("center_justify", justify='center')

# Configure tags for the tip widget as well
tip_text_widget.tag_configure("bold_black", foreground="black", font=bold_font)
tip_text_widget.tag_configure("center_justify", justify='center')
tip_text_widget.tag_configure("bold_red", foreground="red", font=bold_font)


# Initial message
status_text_widget.config(state="normal")
status_text_widget.insert(END, "Welcome! BG Watermark PRO", "bold_white")
status_text_widget.tag_add("center_justify", "1.0", "end")
status_text_widget.config(state="disabled")


# --- Footer ---
footer_frame = Frame(canvas, bg="white", bd=0, highlightthickness=0)
canvas.create_window(322, 630, window=footer_frame, anchor="s", width=644)

footer_text = "© 2025 BG Productions | All Rights Reserved | V 4.09"
footer_label = Label(footer_frame, text=footer_text, bg="white", fg="black", font=("Segoe UI", 9))
footer_label.pack(expand=True) # Center the label
# -------------

# --- Event Bindings ---

# New bindings for path entry fields. Locking is controlled by Return and global click.
input_entry.bind('<Double-1>', lambda e: enable_path_entry(input_entry))
output_entry.bind('<Double-1>', lambda e: enable_path_entry(output_entry))

# Tracers to update 'Show' buttons
input_folder.trace_add("write", update_show_buttons)
output_folder.trace_add("write", update_show_buttons)

# --- Finalize and Run ---
animate_to_center(root)
change_theme_color("#364B61") # Set initial grey theme
cycle_tips() # Start the tip slideshow
root.deiconify() # Make window visible after centering
root.mainloop()
