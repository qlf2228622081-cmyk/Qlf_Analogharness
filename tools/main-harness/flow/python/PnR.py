#
# @file PnR.py
# @author Keren Zhu, Mingjie Liu
# @date 07/07/2019
# @brief The class for implementing one layout for a circuit
#
import magicalFlow
import IdeaPlaceExPy
import anaroutePy
import sys
import os
import Router
import Placer
import gdspy
import json
from device_generation.glovar import tsmc40_glovar as glovar

class PnR(object):
    def __init__(self, magicalDB):
        self.mDB = magicalDB
        self.dDB = magicalDB.designDB.db
        self.tDB = magicalDB.techDB
        self.dDB.findRootCkt()
        self.rootCktIdx = self.dDB.rootCktIdx()
        # debug mode will output .pin and .gr file
        self.halfMetWid = int(glovar.min_w['M1']*1000)/2
        self.gridStep = int((glovar.min_w['M1'] + glovar.min_w['SP'])*1000)
        self.debug = True
        self.params = self.mDB.params
        self.runtime = 0

    def implLayout(self, cktIdx, dirname):
        """
        @brief PnR a circuit in the designDB
        @param the index of subckt
        """
        if self.rootCktIdx == cktIdx:
            self.isTopLevel = True
        else:
            self.isTopLevel = False
        print("PnR: working on ", self.dDB.subCkt(cktIdx).name)
        self.runPlace(cktIdx, dirname)
        self.checkSmallModule(cktIdx)
        self.runRoute(cktIdx, dirname)
        self.dDB.subCkt(cktIdx).isImpl = True
        print("PnR: finished ", self.dDB.subCkt(cktIdx).name)

    def placeOnly(self, cktIdx, dirname):
        """
        @brief PnR a circuit in the designDB
        @param the index of subckt
        """
        if self.rootCktIdx == cktIdx:
            self.isTopLevel = True
        else:
            self.isTopLevel = False
        print("PnR: working on ", self.dDB.subCkt(cktIdx).name)
        self.cktIdx = cktIdx
        self.dirname = dirname
        self.runPlace(cktIdx, dirname)
        self.checkSmallModule(cktIdx)
        self.dDB.subCkt(cktIdx).isImpl = True
        print("PnR: placement finished ", self.dDB.subCkt(cktIdx).name)

    def routeOnly(self):
        """
        @brief PnR a circuit in the designDB
        @param the index of subckt
        """

        self.p.updatePlacementResult()
        self.runRoute(self.cktIdx, self.dirname)
        print("PnR: routing finished ", self.dDB.subCkt(self.cktIdx).name)
            
    def runPlace(self, cktIdx, dirname):
        self.p = Placer.Placer(self.mDB, cktIdx, dirname,self.gridStep, self.halfMetWid)
        #self.p.implRealLayout = False
        #self.p.run()
        #self.p.resetPlacer()
        self.p.implRealLayout = True
        self.p.run()
        self.runtime += self.p.runtime
        self.symAxis = self.p.symAxis
        self.origin = self.p.origin
        self.subShapeList = self.p.subShapeList
        self.upscaleBBox(self.gridStep, self.dDB.subCkt(cktIdx), self.origin)

    def runRoute(self, cktIdx, dirname):
        print("runtime, ", self.runtime)
        ckt = self.dDB.subCkt(cktIdx)
        self.routerNets = []
        for netIdx in range(ckt.numNets()):
            net = ckt.net(netIdx)
            #if net.isPower() and self.isTopLevel:
            #    continue
            self.routerNets.append(netIdx)
        self.findOrigin(cktIdx)
        router = anaroutePy.AnaroutePy()
        router.setCircuitName(ckt.name)
        placeFile = dirname + ckt.name + '.place.gds'
        if self.debug:
            iopinfile = dirname + ckt.name + ".iopin"
            self.writeiopifile(cktIdx, iopinfile)
        router.parseLef(self.params.lef)
        router.parseTechfile(self.params.techfile)
        router.parseGds(placeFile)
        self.routeParsePin(router, cktIdx, dirname+ckt.name+'.gr')  
        router.setGridStep(2*self.gridStep)
        router.setSymAxisX(2*self.symAxis)
        router.setGridOffsetX(2*(self.origin[0] - self.gridStep * 10))
        router.setGridOffsetY(2*(self.origin[1] - self.gridStep * 10))
        print("routing grid off set", 2*(self.origin[0]), 2*(self.origin[1]))
        #router.parseSymNet(dirname+ckt.name+'.symnet')
        if self.isTopLevel:
            for netIdx in self.routerNets:
                net = ckt.net(netIdx)
                if net.isIo():
                    if (not net.isPower()) and (not getattr(self.params, "routeTopLevelSignalIoPorts", True)):
                        continue
                    router.addIOPort(net.name)
        routerPass = router.solve(False)
        router.evaluate()
        if not routerPass:
            raise RuntimeError(
                "Detailed routing failed: top_cell=%s router.solve returned false; "
                "inspect ROUTE_FAILURE/DR Failed diagnostics for the failing net, "
                "phase, symmetry mode, and strict/non-strict attempts" % ckt.name
            )
        router.writeLayoutGds(placeFile, dirname+ckt.name+'.route.gds', True)
        router.writeDumb(placeFile, dirname+ckt.name+'.ioPin') 
        # Read results to flow
        if os.environ.get("MAGICAL_GDS_EXPORT_MAP"):
            print("PnR: skip internal parseGDS for native GDS export map output")
        else:
            ckt.setTechDB(self.tDB)
            ckt.parseGDS(dirname+ckt.name+'.route.gds')
            self.upscaleBBox(self.gridStep, ckt, self.origin)

    def upscaleBBox(self, gridStep, ckt, origin):
        """
        @brief for legalize the boundary box after the routing. The routing wire might change the boundary of placement, so that the bounding box need to be adjust to multiple of grid step
        """
        bBox = ckt.layout().boundary()
        area = self.dbuToUm(bBox.xHi - bBox.xLo)  * self.dbuToUm(bBox.yHi - bBox.yLo)
        spacingX = self.params.blockSpacingFromAreaTableX[0][1]
        for idx in range(len(self.params.blockSpacingFromAreaTableX)):
            if area > self.params.blockSpacingFromAreaTableX[idx][0]:
                spacingX = self.params.blockSpacingFromAreaTableX[idx][1]
        spacingY = self.params.blockSpacingFromAreaTableY[0][1]
        for idx in range(len(self.params.blockSpacingFromAreaTableY)):
            if area > self.params.blockSpacingFromAreaTableY[idx][0]:
                spacingY = self.params.blockSpacingFromAreaTableY[idx][1]
        spacingX = self.umToDbu(spacingX)
        spacingY = self.umToDbu(spacingY)
        xLoLen = origin[0] - bBox.xLo + spacingX
        yLoLen = origin[1] - bBox.yLo + spacingY
        xHiLen = bBox.xHi - origin[0] + spacingX
        yHiLen = bBox.yHi - origin[1] + spacingY
        xLoLen += gridStep - (xLoLen % gridStep)
        xHiLen += gridStep - (xHiLen % gridStep)
        yLoLen += gridStep - (yLoLen % gridStep)
        yHiLen += gridStep - (yHiLen % gridStep)
        ckt.layout().setBoundary( origin[0] - xLoLen,
                                  origin[1] - yLoLen,
                                  origin[0] + xHiLen,
                                  origin[1] + yHiLen)

    def iterateNetPinShapes(self, cktIdx, netIdx, callback):
        ckt = self.dDB.subCkt(cktIdx)
        net = ckt.net(netIdx)
        grPinCount, isPsub, isNwell = self.netPinCount(ckt, net)
        for pinId in range(net.numPins()):
            pinIdx = net.pinIdx(pinId)
            pin = ckt.pin(pinIdx)
            conNode = pin.nodeIdx
            conNet = pin.intNetIdx
            conCkt = self.dDB.subCkt(ckt.node(conNode).graphIdx)
            if not pin.valid:
                continue
            if self.shouldSkipRoutePin(net, pin):
                continue
            if pin.pinType == magicalFlow.PinType.PSUB:
                assert net.isSub, net.name
                if conCkt.implType != magicalFlow.ImplTypePCELL_Cap:
                    continue
            # Router starts as 0 with M1
            for iopinidx in range(conCkt.net(conNet).numIoPins()):
                conLayer = conCkt.net(conNet).ioPinMetalLayer(iopinidx) - 1
                ioshape = conCkt.net(conNet).ioPinShape(iopinidx)
                conShape = self.adjustIoShape(ioshape, ckt.node(conNode).offset(), conCkt.layout().boundary(), ckt.node(conNode).flipVertFlag)
                # GDS and LEF unit mismatch, multiply by 2
                assert conShape[0] <= conShape[2]
                assert conShape[1] <= conShape[3]
                callback(conShape, False)
        if isPsub:
            assert self.cktNeedSub(cktIdx)
            # GDS and LEF unit mismatch, multiply by 2
            for i in range(len(self.subShapeList)):
                if i > 0:
                    continue
                assert self.subShapeList[i][0] <= self.subShapeList[i][2]
                assert self.subShapeList[i][1] <= self.subShapeList[i][3]
                callback(self.subShapeList[0], True)
    def findOrigin(self, cktIdx):
        def updateCallback(shape, isGuardRing):
            if isGuardRing:
                self.updateOriginGuardRing(shape)
            else:
                self.updateOriginPin(shape)
        for netIdx in self.routerNets:
            self.iterateNetPinShapes(cktIdx, netIdx, updateCallback)
        self.origin[0] = int(round(self.origin[0]))
        self.origin[1] = int(round(self.origin[1]))
    def writeiopifile(self, cktIdx, fileName):
        """
        @brief this function write out the .iopin file for router. Primaily for debugging
        """
        ckt = self.dDB.subCkt(cktIdx)
        with open(fileName, 'w') as of:
            for netIdx in self.routerNets:
                net = ckt.net(netIdx)
                if net.isIo():
                    of.write("%s\n"% net.name)

    @staticmethod
    def pinShapeError(context, reason, rawShape=None, adjustedShape=None,
                      layerIdx=None):
        details = dict(context)
        details.update({
            "reason": reason,
            "raw_shape": rawShape,
            "adjusted_shape": adjustedShape,
            "routing_layer": layerIdx,
        })
        raise ValueError(
            "addShape2Pin input invalid: " +
            json.dumps(details, sort_keys=True, default=str)
        )

    @staticmethod
    def pinShapeCoordinates(shape, context, label):
        if shape is None:
            PnR.pinShapeError(context, label + " is missing")
        if all(hasattr(shape, attr) for attr in ("xLo", "yLo", "xHi", "yHi")):
            values = [shape.xLo, shape.yLo, shape.xHi, shape.yHi]
        else:
            try:
                values = list(shape)
            except TypeError:
                PnR.pinShapeError(context, label + " is not a rectangle", shape)
        if len(values) != 4:
            PnR.pinShapeError(
                context, label + " must contain exactly four coordinates", values
            )
        try:
            return [int(value) for value in values]
        except (TypeError, ValueError, OverflowError):
            PnR.pinShapeError(
                context, label + " coordinates are not integer-convertible", values
            )

    @staticmethod
    def resolvePinShape(shape, context, recovery=None):
        if shape is not None:
            return PnR.pinShapeCoordinates(shape, context, "raw shape"), None
        if not recovery:
            PnR.pinShapeError(context, "raw shape is missing and no recovery was provided")
        provenance = recovery.get("provenance")
        if provenance not in ("LEF", "PCell", "ioPin"):
            PnR.pinShapeError(
                context,
                "shape recovery provenance must be LEF, PCell, or ioPin",
                recovery.get("shape"),
            )
        recovered = PnR.pinShapeCoordinates(
            recovery.get("shape"), context, "recovered shape"
        )
        return recovered, {"provenance": provenance, "shape": recovered}

    @staticmethod
    def validatePinShapeInput(rawShape, adjustedShape, layerIdx,
                              routingLayerCount, context):
        raw = PnR.pinShapeCoordinates(rawShape, context, "raw shape")
        adjusted = PnR.pinShapeCoordinates(
            adjustedShape, context, "adjusted shape"
        )
        try:
            layer = int(layerIdx)
        except (TypeError, ValueError, OverflowError):
            PnR.pinShapeError(
                context, "routing layer is not integer-convertible",
                raw, adjusted, layerIdx,
            )
        if layer < 0 or layer >= routingLayerCount:
            PnR.pinShapeError(
                context,
                "routing layer is outside [0, %d)" % routingLayerCount,
                raw, adjusted, layer,
            )
        for label, shape in (("raw shape", raw), ("adjusted shape", adjusted)):
            if shape[0] > shape[2] or shape[1] > shape[3]:
                PnR.pinShapeError(
                    context, label + " has reversed coordinates",
                    raw, adjusted, layer,
                )
            if shape[0] == shape[2] or shape[1] == shape[3]:
                PnR.pinShapeError(
                    context, label + " is degenerate",
                    raw, adjusted, layer,
                )
        return raw, adjusted, layer

    @staticmethod
    def validateIndex(value, count, label, context):
        if not isinstance(value, int) or value < 0 or value >= count:
            PnR.pinShapeError(
                context,
                "%s index %r is outside [0, %d)" % (label, value, count),
            )

    def routeParsePin(self, router, cktIdx, fileName):
        router.init()
        ckt = self.dDB.subCkt(cktIdx)
        routingLayerCount = router.numRoutingLayers()
        pinName = dict()
        pinNameIdx = 0
        if self.debug:
            outFile = open(fileName, 'w')
            outFile.write('gridStep %d\n' % (self.gridStep))
            outFile.write('Offset %d %d\n' % (self.origin[0],self.origin[1]))
            outFile.write('symAxis %d\n' % (self.symAxis))
            specFile = open(fileName + '.spec', 'w')
        for netIdx in self.routerNets:
            net = ckt.net(netIdx)
            grPinCount, isPsub, isNwell = self.netPinCount(ckt, net)
            pinName[netIdx] = dict()
            netIsPower = 0
            if net.isPower() and not self.isSmallModule:
                netIsPower = 1
            if self.debug:
                pass
                #outFile.write(net.name + ' ' + str(netIdx) + ' ' + str(grPinCount) + ' 1\n')
            for pinId in range(net.numPins()):
                pinIdx = net.pinIdx(pinId)
                baseContext = {
                    "top_cell": ckt.name,
                    "net_name": net.name,
                    "net_index": netIdx,
                    "pin_id": pinId,
                    "pin_index": pinIdx,
                }
                self.validateIndex(
                    pinIdx, ckt.numPins(), "pin", baseContext
                )
                pin = ckt.pin(pinIdx)
                conNode = pin.nodeIdx
                conNet = pin.intNetIdx
                self.validateIndex(
                    conNode, ckt.numNodes(), "node", baseContext
                )
                node = ckt.node(conNode)
                childCktIdx = node.graphIdx
                self.validateIndex(
                    childCktIdx, self.dDB.numCkts(), "child circuit", baseContext
                )
                conCkt = self.dDB.subCkt(childCktIdx)
                context = dict(baseContext)
                context.update({
                    "node_name": node.name,
                    "node_index": conNode,
                    "child_circuit": conCkt.name,
                    "internal_net_index": conNet,
                })
                self.validateIndex(
                    conNet, conCkt.numNets(), "internal net", context
                )
                context["pin_name"] = (
                    getattr(pin, "name", None) or conCkt.net(conNet).name
                )
                if not pin.valid:
                    continue
                if self.shouldSkipRoutePin(net, pin):
                    continue
                if pin.pinType == magicalFlow.PinType.PSUB:
                    assert net.isSub, net.name
                    if conCkt.implType != magicalFlow.ImplTypePCELL_Cap:
                        continue
                iopinshapeIsPowerStripe = 0
                ioPinCount = conCkt.net(conNet).numIoPins()
                if ioPinCount <= 0:
                    self.pinShapeError(
                        context,
                        "child internal net has no formal ioPin geometry",
                    )
                if conCkt.net(conNet).isIoPowerStripe(0) and not self.isSmallModule:
                    if conCkt.net(conNet).isIo():
                        continue # do not give router lower level power stripe pin
                    iopinshapeIsPowerStripe = 1
                pinName[netIdx][pinId] = pinNameIdx
                print("addPin", str(pinNameIdx), net.isPower(), iopinshapeIsPowerStripe)
                addedPinIdx = router.addPin(
                    str(pinNameIdx), net.isPower(), iopinshapeIsPowerStripe
                )
                if addedPinIdx != pinNameIdx or router.numPins() != pinNameIdx + 1:
                    self.pinShapeError(
                        context,
                        "addPin/router pin index mismatch: expected %d, returned %d, count %d" %
                        (pinNameIdx, addedPinIdx, router.numPins()),
                    )
                # Router starts as 0 with M
                for iopinidx in range(ioPinCount):
                    conLayer = conCkt.net(conNet).ioPinMetalLayer(iopinidx) - 1
                    ioshape = conCkt.net(conNet).ioPinShape(iopinidx)
                    rawShape, recovery = self.resolvePinShape(ioshape, context)
                    conShape = self.adjustIoShape(
                        rawShape, node.offset(), conCkt.layout().boundary(),
                        node.flipVertFlag,
                    )
                    rawShape, conShape, conLayer = self.validatePinShapeInput(
                        rawShape, conShape, conLayer, routingLayerCount, context
                    )
                    self.emitPinShapeDiagnostic(
                        ckt, net, netIdx, pin, pinId, pinIdx, pinNameIdx,
                        conNode, conNet, conCkt, iopinidx, rawShape, conShape,
                        conLayer, recovery,
                    )
                    # GDS and LEF unit mismatch, multiply by 2
                    router.addShape2Pin(pinNameIdx, conLayer, conShape[0]*2, conShape[1]*2, conShape[2]*2, conShape[3]*2)
                    print("addShape2Pin",pinNameIdx, conLayer, conShape[0]*2, conShape[1]*2, conShape[2]*2, conShape[3]*2)
                    if self.debug:
                        string = "%s %s %d %d %d %d %d %d %d\n" % (str(net.name), str(pinNameIdx), conLayer+1, conShape[0], conShape[1], conShape[2], conShape[3], netIsPower, iopinshapeIsPowerStripe)
                        outFile.write(string)
                pinNameIdx += 1
            if isPsub:
                assert self.cktNeedSub(cktIdx)
                pinName[netIdx]['sub'] = pinNameIdx
                psubContext = {
                    "top_cell": ckt.name,
                    "net_name": net.name,
                    "net_index": netIdx,
                    "pin_id": "sub",
                    "pin_index": None,
                    "node_name": None,
                    "node_index": None,
                    "child_circuit": None,
                    "internal_net_index": None,
                }
                addedPinIdx = router.addPin(
                    str(pinNameIdx), net.isPower(), False
                )
                if addedPinIdx != pinNameIdx or router.numPins() != pinNameIdx + 1:
                    self.pinShapeError(
                        psubContext,
                        "addPin/router pin index mismatch: expected %d, returned %d, count %d" %
                        (pinNameIdx, addedPinIdx, router.numPins()),
                    )
                print("addPin sub", str(pinNameIdx), net.isPower(), False)
                #router.addPin2Net(pinNameIdx, netIdx)
                # GDS and LEF unit mismatch, multiply by 2
                if not self.subShapeList:
                    self.pinShapeError(
                        psubContext,
                        "substrate pin has no guard-ring shape",
                    )
                for i in range(len(self.subShapeList)):
                    if i > 0:
                        continue
                    rawSubShape, subShape, subLayer = self.validatePinShapeInput(
                        self.subShapeList[i], self.subShapeList[i],
                        self.params.psubLayer - 1, routingLayerCount,
                        psubContext,
                    )
                    subRecord = dict(psubContext)
                    subRecord.update({
                        "event": "addShape2Pin_pre_call",
                        "router_pin_index": pinNameIdx,
                        "iopin_index": i,
                        "iopin_count": len(self.subShapeList),
                        "raw_shape": rawSubShape,
                        "adjusted_shape": subShape,
                        "routing_layer": subLayer,
                        "placement_offset": None,
                        "flip_vertical": False,
                        "child_boundary": None,
                        "recovery": {
                            "provenance": "PCell",
                            "source": "guard_ring_subShapeList",
                        },
                    })
                    sys.stderr.write(
                        "PIN_SHAPE_DIAGNOSTIC " +
                        json.dumps(subRecord, sort_keys=True) + "\n"
                    )
                    sys.stderr.flush()
                    router.addShape2Pin(pinNameIdx, subLayer, subShape[0]*2, subShape[1]*2, subShape[2]*2, subShape[3]*2)
                    print("addShape2Pin psub shape", subLayer, subShape[0]*2, subShape[1]*2, subShape[2]*2, subShape[3]*2)
                    if self.debug:
                        string = "%s %s %d %d %d %d %d %d %d\n" % (net.name, str(pinNameIdx), subLayer + 1, subShape[0], subShape[1], subShape[2], subShape[3], 1, 0)
                        outFile.write(string)   
                pinNameIdx += 1
        if self.debug:
            string = "NET_SPEC:\n" 
            specFile.write(string)   
        for netIdx in self.routerNets: 
            net = ckt.net(netIdx)  
            grPinCount, isPsub, isNwell = self.netPinCount(ckt, net)    
            width, cuts, rows, cols = self.determineNetWidthVia(cktIdx, netIdx)
            width = self.dbuToRouterDbu(width)
            routerNetIdx = router.addNet(net.name, width, cuts, net.isPower() and not self.isSmallModule, rows, cols)  
            print("addNet netname", net.name, "width", width, "cuts", cuts, "isPower", net.isPower() and not self.isSmallModule, "rows", rows, "cols", cols)
            if self.debug:
                string = "%s %d %d %d %d %d\n" % (net.name, width, cuts, net.isPower() and not self.isSmallModule, rows, cols)
                specFile.write(string)   
            for pinId in range(net.numPins()):
                if pinId in pinName[netIdx]:
                    print("addPin2Net ", pinName[netIdx][pinId], routerNetIdx)
                    router.addPin2Net(pinName[netIdx][pinId], routerNetIdx)
            if isPsub:
                print("addPin2Net pubs ver", pinName[netIdx]['sub'], routerNetIdx)
                router.addPin2Net(pinName[netIdx]['sub'], netIdx)                

    def emitPinShapeDiagnostic(self, ckt, net, netIdx, pin, pinId, pinIdx,
                               pinNameIdx, conNode, conNet, conCkt, iopinidx,
                               rawShape, adjustedShape, layerIdx, recovery=None):
        node = ckt.node(conNode)
        offset = node.offset()
        boundary = conCkt.layout().boundary()
        record = {
            "event": "addShape2Pin_pre_call",
            "top_cell": ckt.name,
            "net_name": net.name,
            "net_index": netIdx,
            "pin_name": getattr(pin, "name", None) or conCkt.net(conNet).name,
            "pin_id": pinId,
            "pin_index": pinIdx,
            "router_pin_index": pinNameIdx,
            "node_name": node.name,
            "node_index": conNode,
            "child_circuit": conCkt.name,
            "internal_net_index": conNet,
            "iopin_index": iopinidx,
            "iopin_count": conCkt.net(conNet).numIoPins(),
            "raw_shape": list(rawShape),
            "adjusted_shape": list(adjustedShape),
            "routing_layer": layerIdx,
            "placement_offset": [offset.x, offset.y],
            "flip_vertical": bool(node.flipVertFlag),
            "child_boundary": [
                boundary.xLo, boundary.yLo, boundary.xHi, boundary.yHi,
            ],
            "recovery": recovery,
        }
        sys.stderr.write("PIN_SHAPE_DIAGNOSTIC " + json.dumps(record, sort_keys=True) + "\n")
        sys.stderr.flush()

    def updateOriginPin(self, shape):
        xCenter = (shape[0] + shape[2]) / 2
        yCenter = (shape[1] + shape[3]) / 2
        if self.origin[0] > xCenter:
            self.origin[0] = xCenter
        if self.origin[1] > yCenter:  
            self.origin[1] = yCenter
            
    def updateOriginGuardRing(self, shape):
        if self.origin[0] > shape[0] + self.halfMetWid:
            self.origin[0] = shape[0] + self.halfMetWid
        if self.origin[1] > shape[1] + self.halfMetWid:  
            self.origin[1] = shape[1] + self.halfMetWid

    def shouldSkipRoutePin(self, net, pin):
        if not self.isTopLevel:
            return False
        if not net.isPower():
            return False
        if not getattr(self.params, "skipTopLevelNwellBulkPins", False):
            return False
        return pin.pinType == magicalFlow.PinType.NWELL
    @staticmethod
    def flipPin(xLo, xHi, symAxis_2):
        xLo_s = symAxis_2 - xHi
        xHi_s = symAxis_2 - xLo
        return xLo_s, xHi_s

    def cktNeedSub(self, cktIdx):
        ckt = self.dDB.subCkt(cktIdx)
        for netIdx in range(ckt.numNets()):
            net = ckt.net(netIdx)
            _, isPsub, _ = self.netPinCount(ckt, net)
            if isPsub:
                return True
        return False

    @staticmethod
    def netPinCount(ckt, net):
        netPsub = 0
        netNwell = 0
        pinCount = 0
        for pinId in range(net.numPins()):
            pinIdx = net.pinIdx(pinId)
            pin = ckt.pin(pinIdx)
            if pin.pinType == magicalFlow.PinType.PSUB:
                netPsub = 1
            elif pin.pinType == magicalFlow.PinType.NWELL:
                netNwell = 1
                pinCount += 1
            else:
                pinCount += 1
        return pinCount + netPsub, bool(netPsub), bool(netNwell)

    @staticmethod
    def adjustIoShape(ioShape, offset, cellBBox, flipPin):
        if all(hasattr(ioShape, attr) for attr in ("xLo", "yLo", "xHi", "yHi")):
            xLoRaw, yLoRaw, xHiRaw, yHiRaw = (
                ioShape.xLo, ioShape.yLo, ioShape.xHi, ioShape.yHi
            )
        else:
            xLoRaw, yLoRaw, xHiRaw, yHiRaw = ioShape
        if flipPin:
            symAxis = (cellBBox.xLo + cellBBox.xHi)
            xLo, xHi = PnR.flipPin(xLoRaw, xHiRaw, symAxis)
        else:
            xLo = xLoRaw
            xHi = xHiRaw
        xLo = xLo + offset.x 
        xHi = xHi + offset.x 
        yLo = yLoRaw + offset.y
        yHi = yHiRaw + offset.y
        return [xLo, yLo, xHi, yHi]

    @staticmethod
    def rectToPoly(shape):
        newshape = list()
        xlo, ylo, xhi, yhi = shape
        newshape.append(xlo)
        newshape.append(ylo)
        newshape.append(xhi)
        newshape.append(ylo)
        newshape.append(xhi)
        newshape.append(yhi)
        newshape.append(xlo)
        newshape.append(yhi)
        string = ''
        for x in newshape:
            string = string + str(x) + ' '
        return string + '\n'
    
    def checkSmallModule(self, cktIdx):
        ckt = self.dDB.subCkt(cktIdx)
        bbox = ckt.layout().boundary()
        xlen = bbox.xLen()
        ylen = bbox.yLen()
        area = xlen * ylen
        if area < self.params.smallModuleAreaThreshold * 1000 * 1000:
            self.isSmallModule = True
        else:
            self.isSmallModule = False
    def determineNetWidthVia(self, cktIdx, netIdx):
        net = self.dDB.subCkt(cktIdx).net(netIdx)
        wTable = self.params.signalAnalogWireWidthTable
        vTable = self.params.signalAnalogViaCutsTable
        if net.isPower():
            wTable = self.params.powerWireWidthTable
            vTable = self.params.powerViaCutsTable
            if self.isSmallModule:
                wTable = self.params.signalAnalogWireWidthTable # if the module is small. no need to use conservative power table
                vTable = self.params.signalAnalogViaCutsTable
            if (self.dDB.subCkt(cktIdx).name == "DIGITAL_TOP_flat"):
                wTable = self.params.dpowerWireWidthTable
        if net.isDigital():
            wTable = self.params.signalDigitalWireWidthTable
            vTable = self.params.signalDigitalViaCutsTable
        length = self.calcNetLength(cktIdx, netIdx)
        width = wTable[0][1]
        for idx in range(len(wTable)):
            if length > wTable[idx][0]:
                width = wTable[idx][1]
        viaType = vTable[0]
        for idx in range(len(vTable)):
            if length > vTable[idx][0]:
                viaType = vTable[idx]
        print("setwidth", self.dDB.subCkt(cktIdx).name, net.name, width)
        print("setvia", viaType[1], viaType[2], viaType[3])
        return (self.umToDbu(width), viaType[1], viaType[2], viaType[3])
    def calcNetLength(self, cktIdx, netIdx):
        """
        @brief calculate the hpwl. return in um
        """
        bbox = [1e20, 1e20, -1e20, -1e20]
        def unionBBox(shape, dontcare):
            bbox[0] = min(bbox[0], shape[0])
            bbox[1] = min(bbox[1], shape[1])
            bbox[2] = max(bbox[2], shape[2])
            bbox[3] = max(bbox[3], shape[3])
        self.iterateNetPinShapes(cktIdx, netIdx, unionBBox)
        wl = max(bbox[2] - bbox[0], bbox[3] - bbox[1])
        if self.dbuToUm(wl) > 100:
            print("longwire", self.dDB.subCkt(cktIdx).name, self.dDB.subCkt(cktIdx).net(netIdx).name, self.dbuToUm(wl))
        return self.dbuToUm(wl)

    def umToDbu(self, um):
        return int(float(self.tDB.units().dbu) * um)
    def dbuToUm(self, dbu):
        return float(dbu) / self.tDB.units().dbu
    def dbuToRouterDbu(self, dbu): #FIXME
        return dbu * 2
