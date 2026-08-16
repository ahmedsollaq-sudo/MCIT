HIERARCHY EXPLORER — FILE-DRIVEN OFFLINE EDITION

WINDOWS
Double-click start-windows.bat.

MAC / LINUX
Open Terminal in this folder and run: sh start-mac-linux.sh

Python is required only to serve the local files safely to your browser.

DATA FILE
Edit data/data.csv. It is comma-delimited with one subgroup per record:
Group Name,Subgroup Code,Subgroup Name,Subgroup Type,Subgroup Description,attachments/filename.pdf

Use double quotes around descriptions containing commas or multiple lines. Inside a quoted value, write a double quote twice to escape it.

ATTACHMENTS
Place every referenced local file in the attachments folder. The overview page displays only subgroup code and name. Clicking a subgroup opens its detail page, which displays the code, name, type, multiline description, and a separate file link. Clicking Edit enables changes to the subgroup code, name, type, description, and local file link. The Attach file button copies a selected file into attachments and updates the link field; click Save afterward to write the new link and other changes to data/data.csv and return to normal view mode. If a filename already exists, the uploaded file receives a numbered filename so the existing file is preserved. Clicking the file link opens the attachment in a new browser tab.

The server accepts UTF-8 and Windows-1252 CSV input. When a Windows-1252 file is edited and saved, it is normalized to UTF-8 automatically.

To add an empty group, click the + button beside Collapse all, enter the group name in the popup, and click Save. The group is appended to the end of data/data.csv with the remaining five fields empty. Duplicate group names are not added.

To add a subgroup, expand its group and click the + link at the end of the subgroup list. Enter the subgroup code, name, type, multiline description, and optionally select an attachment. Save copies the file into attachments and inserts the new CSV row immediately after that group's existing subgroup rows. For an empty group, its empty row is filled with the new subgroup instead.

Delete controls are hidden by default. Click Edit beside the + group button to show all group and subgroup delete controls; click Edit again to hide them. Each deletion opens a "Delete Confirmation" dialog with the message "Are you sure you want delete this item". Deleting a group removes all of its rows from data/data.csv. Deleting a subgroup removes only that subgroup; when it is the last subgroup, the CSV row is changed to an empty group row so the group remains. Attachment files are not deleted because another record may reference the same file.

DESIGN
All colors and display styling are controlled through design.css. The group and subgroup name sizes can be adjusted using --group-name-font-size and --subgroup-name-font-size. Desktop displays a maximum of five groups per row; additional groups continue on a new row. Pagination displays a maximum of ten groups per page.

Older five-column CSV files remain supported. Their subgroup type is treated as blank and the file is upgraded to the six-column schema when a change is saved.

CONFIGURATION
Application configuration is stored in config/config.json. The subgroup type dropdowns, colored subgroup dots, and page legend load from administration.subgroupTypes. Each entry has a value and hexadecimal color. Add, remove, rename, recolor, or reorder these objects to administer the types. administration.defaultSubgroupTypeColor is used for blank or unrecognized types. The application and administration sections can hold additional settings in future updates.
