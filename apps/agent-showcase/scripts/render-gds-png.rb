#!/usr/bin/env ruby
# Render a GDS file to a deterministic PNG for the PCS-Harness recording UI.
#
# Usage:
#   klayout -z -r scripts/render-gds-png.rb -rd input=foo.gds -rd output=foo.png

include RBA
require "fileutils"

input = $input
output = $output
width = ($width || "1200").to_i
height = ($height || "900").to_i

raise "input is required" if input.nil? || input.empty?
raise "output is required" if output.nil? || output.empty?

app = Application.instance
main_window = app.main_window
main_window.load_layout(input, 0)
view = main_window.current_view
raise "failed to create layout view" if view.nil?

view.set_config("background-color", "#ffffff")
view.set_config("grid-color", "#7d7d7d")
view.set_config("grid-visible", "true")
view.set_config("text-color", "#f5a400")
view.max_hier
view.add_missing_layers
palette = [0xff8080, 0x00d070, 0x00a0d8, 0x8b70ff, 0x55c800, 0xf5a400, 0x007060]
view.each_layer.with_index do |layer, index|
  color = palette[index % palette.length]
  layer.fill_color = color
  layer.frame_color = color
  layer.dither_pattern = 1
end

view.zoom_fit
FileUtils.mkdir_p(File.dirname(output))
view.save_image(output, width, height)
