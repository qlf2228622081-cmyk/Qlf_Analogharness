/**
 * @file   wrLayout.cpp
 * @brief  Output file writer - final layout
 * @author Hao Chen
 * @date   11/21/2019
 *
 **/
using namespace std;
#include "wrLayout.hpp"
#include "wrGds.hpp"

#include <cstdlib>
#include <fstream>
#include <sstream>

PROJECT_NAMESPACE_START

namespace {

inline String_t trimCopy(const String_t& str) {
  const String_t whitespace = " \t\r\n";
  const size_t first = str.find_first_not_of(whitespace);
  if (first == String_t::npos) {
    return "";
  }
  const size_t last = str.find_last_not_of(whitespace);
  return str.substr(first, last - first + 1);
}

inline void stripComment(String_t& line) {
  const size_t pos = line.find('#');
  if (pos != String_t::npos) {
    line = line.substr(0, pos);
  }
}

} // namespace

void LayoutWriter::writeGds(const String_t& placementFilename, const String_t& outputFilename, const bool bFlatten) {
  GdsDB gdsDB;

  if (!readPlacementGds(placementFilename, gdsDB)) {
    fprintf(stderr, "LayoutWriter::%s ERROR: Write GDS Layout Failed!\n", __func__);
    return;
  }
  const Int_t gds_unit = std::round(1e-6 / gdsDB.precision());
  const Int_t db_unit = _cir.lef().units().databaseNumber();
  const Float_t scale =  (Float_t)gds_unit / db_unit;

  if (!loadGdsExportMapFromEnv()) {
    fprintf(stderr, "LayoutWriter::%s ERROR: Failed to load MAGICAL_GDS_EXPORT_MAP.\n", __func__);
    return;
  }

  String_t topCellName = this->topCellName(gdsDB);
  GdsCell& gdsCell = *gdsDB.getCell(topCellName);

  addRoutingLayout(gdsCell, scale);

  if (bFlatten) { 
    auto flatCell = gdsDB.extractCell(topCellName);
    flatCell.setName(flatCell.name() + "_flat");
    gdsDB.cells().clear();
    gdsDB.addCell(flatCell);
  }

  remapGdsDB(gdsDB);
  writeGdsExportMapReport(outputFilename);

  GdsParser::GdsDB::GdsWriter gw(gdsDB);
  gw(outputFilename.c_str());
}


/////////////////////////////////////////
//    Private functions                //
/////////////////////////////////////////
bool LayoutWriter::readPlacementGds(const String_t& filename, GdsDB& gdsDB) {
  GdsParser::GdsDB::GdsReader gdsr(gdsDB);
  if (!gdsr(filename)) {
    fprintf(stderr, "LayoutWriter::%s ERROR: Cannot open placement file %s!\n", __func__, filename.c_str());
    return false;
  }

  return true;
}

void LayoutWriter::addRoutingLayout(GdsCell& gdsCell, const Float_t scale) {
  UInt_t i;
  const Net* cpNet;
  Cir_ForEachNet(_cir, cpNet, i) {
    const Vector_t<Pair_t<Box<Int_t>, Int_t>>& vWires = cpNet->vWires();
    for (const Pair_t<Box<Int_t>, Int_t>& pair : vWires) {
      const Box<Int_t>& box = pair.first;
      const Int_t layerIdx = pair.second;
      const Int_t maskIdx = _cir.layerIdx2MaskIdx(pair.second);
      if (layerIdx > (Int_t)_cir.lef().routingLayerIdx2LayerIdx(5))
        addBox2Cell(gdsCell, maskIdx, box, scale, 40);
      else
        addBox2Cell(gdsCell, maskIdx, box, scale, 0);
    }
    if (cpNet->bIOPort()) {
      const Pin& pin = _cir.pin(cpNet->pinIdx(0));
      const Int_t layerIdx = pin.minLayerIdx();
      const Box<Int_t>& box = pin.box(layerIdx, 0);
      const Int_t maskIdx = _cir.layerIdx2MaskIdx(layerIdx);
      addTxt2Cell(gdsCell, maskIdx, box.center(), cpNet->name(), 20, scale);
    }
  }
}

String_t LayoutWriter::topCellName(const GdsDB& gdsDB) {
  UMap_t<String_t, bool> cellNameFoundMap;
  const auto& cells = gdsDB.cells();
  for (Int_t i = cells.size() - 1; i >= 0; --i) {
    cellNameFoundMap[cells.at(i).name()] = false;
  }
  for (const auto& cell : cells) {
    for (const auto& obj : cell.objects()) {
      String_t name;
      GdsParser::GdsDB::GdsObjectHelpers()(obj.first, obj.second, GetSRefNameAction(name));
      if (name != "") {
        cellNameFoundMap[name] = true;
      }
    }
  }
  for (const auto& pair : cellNameFoundMap) {
    if (pair.first != "" and !pair.second) {
      return pair.first;
    }
  }
  return "";
}

void LayoutWriter::addBox2Cell(GdsCell& gdsCell, const Int_t maskIdx, const Box<Int_t>& box, const Float_t scale, const Int_t dataType) {
  Vector_t<GdsPoint> vPts;
  auto scalePoint = [&] (GdsPoint& pt) {
    Int_t x = std::round(pt.x() * scale);
    Int_t y = std::round(pt.y() * scale);
    pt = GdsPoint(x, y);
  }; 

  GdsPoint pt0(box.xl(), box.yl());
  GdsPoint pt1(box.xl(), box.yh());
  GdsPoint pt2(box.xh(), box.yh());
  GdsPoint pt3(box.xh(), box.yl());
  GdsPoint pt4(box.xl(), box.yl());

  scalePoint(pt0);
  scalePoint(pt1);
  scalePoint(pt2);
  scalePoint(pt3);
  scalePoint(pt4);

  vPts.emplace_back(pt0);
  vPts.emplace_back(pt1);
  vPts.emplace_back(pt2);
  vPts.emplace_back(pt3);
  vPts.emplace_back(pt4);

  gdsCell.addPolygon(maskIdx, dataType, vPts);

}

void LayoutWriter::addTxt2Cell(GdsCell& gdsCell, const Int_t maskIdx, const Point<Int_t>& pt,  const String_t& txt, const Int_t size, const Float_t scale) {

  auto scalePoint = [&] (GdsPoint& pt) {
    Int_t x = std::round(pt.x() * scale);
    Int_t y = std::round(pt.y() * scale);
    pt = GdsPoint(x, y);
  }; 

  GdsPoint gdsPt(pt.x(), pt.y());
  scalePoint(gdsPt);

  gdsCell.addText(100 + maskIdx,
                  std::numeric_limits<Int_t>::max(),
                  0,
                  txt,
                  gdsPt,
                  std::numeric_limits<Int_t>::max(),
                  5, 0, 0.2, 0);
}

bool LayoutWriter::loadGdsExportMapFromEnv() {
  _bUseGdsExportMap = false;
  _gdsExportMapPath = "";
  _gdsExportMap.clear();
  _gdsExportMappedCounts.clear();
  _gdsExportUnmappedShapeCounts.clear();
  _gdsExportTextCounts.clear();

  const char* envValue = std::getenv("MAGICAL_GDS_EXPORT_MAP");
  if (envValue == nullptr || String_t(envValue).empty()) {
    return true;
  }

  _gdsExportMapPath = envValue;
  return loadGdsExportMap(_gdsExportMapPath);
}

bool LayoutWriter::loadGdsExportMap(const String_t& filename) {
  std::ifstream fp(filename);
  if (!fp.good()) {
    fprintf(stderr, "LayoutWriter::%s ERROR: Cannot open GDS export map %s.\n", __func__, filename.c_str());
    return false;
  }

  String_t line;
  UInt_t lineNum = 0;
  while (std::getline(fp, line)) {
    ++lineNum;
    stripComment(line);
    line = trimCopy(line);
    if (line.empty()) {
      continue;
    }

    std::istringstream iss(line);
    Int_t inputLayer = 0;
    Int_t inputDatatype = 0;
    Int_t outputLayer = 0;
    Int_t outputDatatype = 0;
    if (!(iss >> inputLayer >> inputDatatype >> outputLayer >> outputDatatype)) {
      fprintf(stderr, "LayoutWriter::%s ERROR: Invalid export map row %u in %s: %s\n",
              __func__, lineNum, filename.c_str(), line.c_str());
      return false;
    }
    String_t name;
    std::getline(iss, name);
    name = trimCopy(name);
    if (name.empty()) {
      name = "unnamed";
    }

    const LayerDataTypeKey key(inputLayer, inputDatatype);
    GdsExportMapValue value;
    value.layer = outputLayer;
    value.datatype = outputDatatype;
    value.name = name;
    _gdsExportMap[key] = value;
  }

  if (_gdsExportMap.empty()) {
    fprintf(stderr, "LayoutWriter::%s ERROR: GDS export map %s contains no mapping rows.\n",
            __func__, filename.c_str());
    return false;
  }

  _bUseGdsExportMap = true;
  fprintf(stderr, "LayoutWriter::%s INFO: Loaded %zu GDS export map rows from %s.\n",
          __func__, _gdsExportMap.size(), filename.c_str());
  return true;
}

bool LayoutWriter::remapLayerDatatype(Int_t& layer, Int_t& datatype) {
  if (!_bUseGdsExportMap) {
    return false;
  }
  const LayerDataTypeKey original(layer, datatype);
  const auto iter = _gdsExportMap.find(original);
  if (iter == _gdsExportMap.end()) {
    _gdsExportUnmappedShapeCounts[original] += 1;
    return false;
  }

  layer = iter->second.layer;
  datatype = iter->second.datatype;
  _gdsExportMappedCounts[original] += 1;
  return true;
}

struct RemapGdsExportShapeAction {
  LayoutWriter& writer;

  explicit RemapGdsExportShapeAction(LayoutWriter& w) : writer(w) {}

  template<typename ObjectType>
  void operator()(::GdsParser::GdsRecords::EnumType type, ObjectType* object) {
    remap(type, object);
  }

  String_t message() const {
    return "RemapGdsExportShapeAction";
  }

  template<typename ObjectType>
  void remap(::GdsParser::GdsRecords::EnumType, ObjectType*) {}

  void remap(::GdsParser::GdsRecords::EnumType, ::GdsParser::GdsDB::GdsPolygon* object) {
    Int_t layer = object->layer();
    Int_t datatype = object->datatype();
    writer.remapLayerDatatype(layer, datatype);
    object->setLayer(layer);
    object->setDatatype(datatype);
  }

  void remap(::GdsParser::GdsRecords::EnumType, ::GdsParser::GdsDB::GdsRectangle* object) {
    Int_t layer = object->layer();
    Int_t datatype = object->datatype();
    writer.remapLayerDatatype(layer, datatype);
    object->setLayer(layer);
    object->setDatatype(datatype);
  }

  void remap(::GdsParser::GdsRecords::EnumType, ::GdsParser::GdsDB::GdsPath* object) {
    Int_t layer = object->layer();
    Int_t datatype = object->datatype();
    writer.remapLayerDatatype(layer, datatype);
    object->setLayer(layer);
    object->setDatatype(datatype);
  }

  void remap(::GdsParser::GdsRecords::EnumType, ::GdsParser::GdsDB::GdsText* object) {
    writer._gdsExportTextCounts[LayoutWriter::LayerDataTypeKey(object->layer(), object->texttype())] += 1;
  }
};

void LayoutWriter::remapGdsDB(GdsDB& gdsDB) {
  if (!_bUseGdsExportMap) {
    return;
  }

  for (auto& cell : gdsDB.cells()) {
    for (auto& obj : cell.objects()) {
      GdsParser::GdsDB::GdsObjectHelpers()(obj.first, obj.second, RemapGdsExportShapeAction(*this));
    }
  }
}

void LayoutWriter::writeGdsExportMapReport(const String_t& outputFilename) const {
  if (!_bUseGdsExportMap) {
    return;
  }

  const String_t reportFilename = outputFilename + ".export_map_report.md";
  std::ofstream fp(reportFilename);
  if (!fp.good()) {
    fprintf(stderr, "LayoutWriter::%s WARNING: Cannot write GDS export map report %s.\n",
            __func__, reportFilename.c_str());
    return;
  }

  fp << "# MAGICAL GDS Export Map Report\n\n";
  fp << "- Output GDS: `" << outputFilename << "`\n";
  fp << "- Export map: `" << _gdsExportMapPath << "`\n";
  fp << "- Map rows: " << _gdsExportMap.size() << "\n";
  fp << "- Text records: left unchanged in Native Sky130 Export Phase 1.\n\n";

  fp << "## Mapped Shape Layers\n\n";
  fp << "| Input layer | Input datatype | Output layer | Output datatype | Name | Count |\n";
  fp << "| ---: | ---: | ---: | ---: | --- | ---: |\n";
  for (const auto& pair : _gdsExportMappedCounts) {
    const auto iter = _gdsExportMap.find(pair.first);
    if (iter == _gdsExportMap.end()) {
      continue;
    }
    fp << "| " << pair.first.first << " | " << pair.first.second
       << " | " << iter->second.layer << " | " << iter->second.datatype
       << " | " << iter->second.name << " | " << pair.second << " |\n";
  }

  fp << "\n## Preserved Unmapped Shape Layers\n\n";
  fp << "| Layer | Datatype | Count | Reason |\n";
  fp << "| ---: | ---: | ---: | --- |\n";
  for (const auto& pair : _gdsExportUnmappedShapeCounts) {
    fp << "| " << pair.first.first << " | " << pair.first.second
       << " | " << pair.second << " | not listed in MAGICAL_GDS_EXPORT_MAP |\n";
  }

  fp << "\n## Preserved Text Layers\n\n";
  fp << "| Text layer | Texttype | Count | Reason |\n";
  fp << "| ---: | ---: | ---: | --- |\n";
  for (const auto& pair : _gdsExportTextCounts) {
    fp << "| " << pair.first.first << " | " << pair.first.second
       << " | " << pair.second << " | native pin label/shape export deferred |\n";
  }
}


PROJECT_NAMESPACE_END
