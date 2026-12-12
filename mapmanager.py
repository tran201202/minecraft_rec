class Mapmanager():
    def __init__(self):
        self.model = 'block'
        self.texture = 'block.png'
        self.color = (0.2, 0.2, 0.35, 1)
        self.startNew()
        self.addBlock((0,10,0))

    def startNew(self):
        self.land = render.attachNewNode('land')

    def assBlock(self, posistion):
        self.block = loader.loadModel(self.model)
        self.blocksetTexture(loader.LoadTexture(self.texture))
        self.blocksetPos(posistion)
        self.block.setColor(self.color)
        self.block.reparrentTo(self.landddddd)