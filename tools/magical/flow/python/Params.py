##
# @file Params.py
# @author Keren Zhu
# @date 06/27/2019
# @brief The parameters of the flow
#

import json
import math

class Params:
    """
    @brief Parameter class
    """
    def __init__(self):
        """
        @brief initialization
        """
        self.spectre_netlist = None # Input spectre netlist file
        self.hspice_netlist = None # Input hspice netlist file
        self.simple_tech_file = "" # Input simple tech file
        self.techfile = ""
        self.lef = ""
        self.vddNetNames = ["VDD", "vdd", "vdda", "vddd"]
        self.vssNetNames = ["VSS", "GND", "vss", "gnd", "vssa", "vssd"]
        self.digitalNetNames = ["clk"]
        self.stdCells = ['SR_Latch_LVT','NR2D8BWP_LVT','BUFFD4BWP_LVT','DFCND4BWP_LVT','INVD4BWP_LVT','DFCNQD2BWP_LVT', 'DFCND4BWP_LVT_stupid']
        self.resultDir = None
        self.powerLayer = 6 # m6
        self.psubLayer = self.powerLayer # same as power pin
        self.smallModuleAreaThreshold = 60 # um^2
        # [um in length, um in width]
        self.signalAnalogWireWidthTable = \
        [ [0, 0.1],  [120, 0.2]]
        self.signalDigitalWireWidthTable = \
        [ [0, 0.1], [100, 0.12]]
        self.powerWireWidthTable = \
        [[0, 0.5]]
        self.dpowerWireWidthTable = \
        [[0, 0.3]]
        # via  [um in length, # of cuts, # of rols, # of cols]
        self.signalAnalogViaCutsTable = \
        [[0, 2, 1, 2], [80, 4, 2, 2], [120, 9, 3, 3]]
        self.signalDigitalViaCutsTable = \
        [[0, 2, 1, 2], [120, 4, 2, 2]]
        self.powerViaCutsTable = \
        [[0, 4, 2, 2], [100, 9, 3, 3]]
        # Additional spacing
        # increase module spacing by area [um^2, um]
        self.blockSpacingFromAreaTableX = \
        [[0.0, 0.2], [100,0.8]]
        self.blockSpacingFromAreaTableY = \
        [[0.0, 0.2], [100, 0.4]]
        self.useGuardRing = True
        self.usePowerStripe = True
        self.usePowerCurrentFlow = True
        self.useDeviceSubGuardRing = False
        self.guardRingMarginUm = 0.08
        self.preserveMosBulkEqualPins = False
        self.routeMosBulkEqualBodyPins = True
        self.excludeSymNetNames = []
        self.excludeSymInstNames = []

    def printWelcome(self):
        """
        @brief print welcome message
        """
        content = """\
========================================================
    MAGICAL: Machine Generated Analog IC Layout            
        https://github.com/magical-eda/MAGICAL
========================================================"""
        print(content)

    def printHelp(self):
        """
        @brief print help message for JSON parameters
        """
        content = """\
                    JSON Parameters
========================================================
spectre_netlist [required for spectre netlist]    | input .sp file 
hspice_netlist [required for hspice netlist]    | input .sp file 
simple_tech_file [required]    | input simple techfile 
        """ % (self.spectre_netlist,
                self.hspice_netlist,
                self.simple_tech_file
                )
        print(content)


    def toJson(self):
        """
        @brief convert to json  
        """
        data = dict()
        data['spectre_netlist'] = self.spectre_netlist
        data['hspice_netlist'] = self.hspice_netlist
        data['simple_tech_file'] = self.simple_tech_file
        data['resultDir'] = self.resultDir
        data['useGuardRing'] = self.useGuardRing
        data['usePowerStripe'] = self.usePowerStripe
        data['usePowerCurrentFlow'] = self.usePowerCurrentFlow
        data['useDeviceSubGuardRing'] = self.useDeviceSubGuardRing
        data['guardRingMarginUm'] = self.guardRingMarginUm
        data['preserveMosBulkEqualPins'] = self.preserveMosBulkEqualPins
        data['routeMosBulkEqualBodyPins'] = self.routeMosBulkEqualBodyPins
        data['excludeSymNetNames'] = self.excludeSymNetNames
        data['excludeSymInstNames'] = self.excludeSymInstNames
        return data 

    def fromJson(self, data):
        """
        @brief load form json 
        """
        if 'spectre_netlist' in data: self.spectre_netlist = data['spectre_netlist']
        if 'hspice_netlist' in data: self.hspice_netlist = data['hspice_netlist']
        if 'simple_tech_file' in data: self.simple_tech_file = data['simple_tech_file']
        if 'resultDir' in data: self.resultDir = data['resultDir']
        if 'lef' in data : self.lef = data['lef']
        if 'techfile' in data : self.techfile = data['techfile']
        if 'vddNetNames' in data : self.vddNetNames = data['vddNetNames']
        if 'vssNetNames' in data : self.vssNetNames = data['vssNetNames']
        if 'powerLayer' in data : self.powerLayer = data['powerLayer']
        if 'psubLayer' in data : self.psubLayer = data['psubLayer']
        if 'smallModuleAreaThreshold' in data : self.smallModuleAreaThreshold = data['smallModuleAreaThreshold']
        if 'signalAnalogWireWidthTable' in data : self.signalAnalogWireWidthTable = data['signalAnalogWireWidthTable']
        if 'signalAnalogViaCutsTable' in data : self.signalAnalogViaCutsTable = data['signalAnalogViaCutsTable']
        if 'powerWireWidthTable' in data : self.powerWireWidthTable = data['powerWireWidthTable']
        if 'powerViaCutsTable' in data : self.powerViaCutsTable = data['powerViaCutsTable']
        if 'blockSpacingFromAreaTableX' in data : self.blockSpacingFromAreaTableX = data['blockSpacingFromAreaTableX']
        if 'blockSpacingFromAreaTableY' in data : self.blockSpacingFromAreaTableY = data['blockSpacingFromAreaTableY']
        if 'useGuardRing' in data : self.useGuardRing = data['useGuardRing']
        if 'usePowerStripe' in data : self.usePowerStripe = data['usePowerStripe']
        if 'usePowerCurrentFlow' in data : self.usePowerCurrentFlow = data['usePowerCurrentFlow']
        if 'useDeviceSubGuardRing' in data : self.useDeviceSubGuardRing = data['useDeviceSubGuardRing']
        if 'guardRingMarginUm' in data : self.guardRingMarginUm = data['guardRingMarginUm']
        if 'preserveMosBulkEqualPins' in data : self.preserveMosBulkEqualPins = data['preserveMosBulkEqualPins']
        if 'routeMosBulkEqualBodyPins' in data : self.routeMosBulkEqualBodyPins = data['routeMosBulkEqualBodyPins']
        if 'excludeSymNetNames' in data : self.excludeSymNetNames = data['excludeSymNetNames']
        if 'excludeSymInstNames' in data : self.excludeSymInstNames = data['excludeSymInstNames']

    def dump(self, filename):
        """
        @brief dump to json file 
        """
        with open(filename, 'w') as f:
            json.dump(self.toJson(), f)

    def load(self, filename):
        """
        @brief load from json file 
        """
        with open(filename, 'r') as f:
            self.fromJson(json.load(f))

    def __str__(self):
        """
        @brief string 
        """
        return str(self.toJson())

    def __repr__(self):
        """
        @brief print 
        """
        return self.__str__()
