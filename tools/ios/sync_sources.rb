#!/usr/bin/env ruby
# Registers every Swift file under apps/ios/PocketNav/ with the PocketNav
# target, drops references to deleted files, and links the local RoverLogic
# package. Idempotent. Run from anywhere:
#   ruby tools/ios/sync_sources.rb
# Do not hand-edit project.pbxproj to add sources; run this instead.
require 'xcodeproj'

root = File.expand_path('../..', __dir__)
proj_path = File.join(root, 'apps/ios/PocketNav.xcodeproj')
app_dir = File.join(root, 'apps/ios/PocketNav')
proj = Xcodeproj::Project.open(proj_path)
target = proj.targets.find { |t| t.name == 'PocketNav' } or abort('PocketNav target not found')
group_class = Xcodeproj::Project::Object::PBXGroup
app_group = proj.main_group.recursive_children.find do |g|
  g.is_a?(group_class) && g.real_path.to_s == app_dir
end or abort('PocketNav group not found')

added = []
removed = []
phase = target.source_build_phase

phase.files.dup.each do |build_file|
  ref = build_file.file_ref
  next unless ref.respond_to?(:real_path)
  path = ref.real_path.to_s
  next unless path.start_with?(app_dir + '/') && path.end_with?('.swift')
  next if File.exist?(path)
  build_file.remove_from_project
  ref.remove_from_project
  removed << path
end

known = phase.files_references.compact.map { |r| r.real_path.to_s }
Dir.glob(File.join(app_dir, '**', '*.swift')).sort.each do |abs|
  next if known.include?(abs)
  group = app_group
  File.dirname(abs).sub(app_dir, '').split('/').reject(&:empty?).each do |part|
    child = group.children.find { |c| c.is_a?(group_class) && c.display_name == part }
    group = child || group.new_group(part, part)
  end
  ref = group.new_reference(abs)
  phase.add_file_reference(ref)
  added << abs
end

# Bundled models: every Core ML package and JSON sidecar under apps/ios/Models/
# goes into the Resources phase, the same way InsectActivity.mlpackage is.
models_dir = File.join(root, 'apps/ios/Models')
resources = target.resources_build_phase
bundled = resources.files_references.compact.map { |r| r.real_path.to_s }
resources_added = []
Dir.glob(File.join(models_dir, '*.{mlpackage,json}')).sort.each do |abs|
  next if bundled.include?(abs)
  ref = app_group.new_reference(abs)
  ref.last_known_file_type = 'folder.mlpackage' if abs.end_with?('.mlpackage')
  resources.add_file_reference(ref)
  resources_added << abs
end

package_added = false
if File.exist?(File.join(root, 'apps/ios/Logic/Package.swift'))
  local_class = Xcodeproj::Project::Object::XCLocalSwiftPackageReference
  refs = proj.root_object.package_references
  unless refs.any? { |r| r.is_a?(local_class) && r.relative_path == 'Logic' }
    ref = proj.new(local_class)
    ref.relative_path = 'Logic'
    refs << ref
    dep = proj.new(Xcodeproj::Project::Object::XCSwiftPackageProductDependency)
    dep.product_name = 'RoverLogic'
    target.package_product_dependencies << dep
    build_file = proj.new(Xcodeproj::Project::Object::PBXBuildFile)
    build_file.product_ref = dep
    target.frameworks_build_phase.files << build_file
    package_added = true
  end
end

proj.save
strip = ->(p) { p.sub(root + '/', '') }
puts "added: #{added.map(&strip).join(', ')}" unless added.empty?
puts "removed: #{removed.map(&strip).join(', ')}" unless removed.empty?
puts "bundled: #{resources_added.map(&strip).join(', ')}" unless resources_added.empty?
puts 'linked local package RoverLogic' if package_added
puts "sources in target: #{phase.files.count}"
