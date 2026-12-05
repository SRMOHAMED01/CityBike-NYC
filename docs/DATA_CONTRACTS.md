# Data contracts

The official discovery endpoint returned GBFS 1.1. On inspection, station_information, station_status and system_regions had a TTL of 60 seconds. Station IDs and short names are stored as strings, coordinates as numeric values, and flags accept booleans or integer 0/1. Feed TTL controls subsequent polling. Keep acquisition time and last_reported separately. Preserve source bytes before decoding records. Invalid records remain traceable to the archived response.

Trip ZIPs may contain multiple CSV parts. The bootstrap loader keeps local New York timestamps and station IDs. Validate the actual organizer schema before introducing cloud batch and longitude/latitude-based station matching.

## Historical archive inspection

Read-only range requests inspected the ZIP directory and the headers of all four
CSV parts in the organizer's April 2026 archive. The compressed object measured
164,592,563 bytes. The headers matched across parts and contained ride ID, bike
type, local start/end timestamps, origin and destination IDs and names, endpoint
latitudes and longitudes, and membership. A full-month row count, chronology,
null rates, station matching coverage and benchmark require a full pass.
